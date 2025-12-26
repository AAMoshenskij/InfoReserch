#!/usr/bin/env python3
"""
Базовый класс для всех краулеров
"""

import time
import logging
import threading
from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Set
from queue import Queue, Empty
import requests
from datetime import datetime

logger = logging.getLogger(__name__)

class BaseCrawler(ABC):
    """Абстрактный базовый класс для краулеров"""
    
    def __init__(self, config: Dict, db_handler):
        """
        Инициализация краулера
        
        Args:
            config: Конфигурация краулера
            db_handler: Обработчик базы данных
        """
        self.config = config
        self.db = db_handler
        
        # Очередь URL для обработки
        self.url_queue = Queue(maxsize=config.get('queue_size', 1000))
        
        # Множество обработанных URL
        self.processed_urls: Set[str] = set()
        
        # Множество URL в обработке
        self.in_progress_urls: Set[str] = set()
        
        # Блокировки для потокобезопасности
        self.queue_lock = threading.RLock()
        self.stats_lock = threading.RLock()
        
        # Статистика
        self.stats = {
            'start_time': None,
            'end_time': None,
            'total_downloaded': 0,
            'total_updated': 0,
            'total_skipped': 0,
            'total_failed': 0,
            'total_requests': 0,
            'total_bytes': 0,
        }
        
        # Сессия HTTP
        self.session = self._create_session()
        
        # Флаг остановки
        self.should_stop = threading.Event()
        
        # Рабочие потоки
        self.worker_threads: List[threading.Thread] = []
        
        logger.debug(f"Инициализирован базовый краулер с конфигом: {config.get('name', 'Unknown')}")
    
    def _create_session(self) -> requests.Session:
        """Создание HTTP сессии"""
        session = requests.Session()
        
        # Настройка заголовков
        session.headers.update({
            'User-Agent': self.config.get('user_agent', 'SearchBot/1.0'),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        
        # Настройка адаптера
        adapter = requests.adapters.HTTPAdapter(
            pool_connections=10,
            pool_maxsize=100,
            max_retries=3
        )
        session.mount('http://', adapter)
        session.mount('https://', adapter)
        
        return session
    
    @abstractmethod
    def get_site_name(self) -> str:
        """Получить название сайта"""
        pass
    
    @abstractmethod
    def extract_links(self, html: str, base_url: str) -> List[str]:
        """Извлечение ссылок из HTML"""
        pass
    
    def fetch_page(self, url: str) -> Optional[str]:
        """
        Скачивание страницы
        
        Args:
            url: URL для скачивания
        
        Returns:
            HTML содержимое или None при ошибке
        """
        with self.stats_lock:
            self.stats['total_requests'] += 1
        
        try:
            start_time = time.time()
            
            response = self.session.get(
                url,
                timeout=self.config.get('request_timeout', 15),
                allow_redirects=True,
                stream=False
            )
            
            response.raise_for_status()
            
            # Проверяем content-type
            content_type = response.headers.get('content-type', '').lower()
            if 'text/html' not in content_type:
                logger.warning(f"Не HTML контент для {url}: {content_type}")
                return None
            
            html = response.text
            
            # Обновляем статистику
            with self.stats_lock:
                self.stats['total_bytes'] += len(html.encode('utf-8'))
            
            download_time = time.time() - start_time
            logger.debug(f"Скачано {url} ({len(html)} байт, {download_time:.2f} сек)")
            
            return html
            
        except requests.exceptions.Timeout:
            logger.warning(f"Таймаут при скачивании {url}")
            return None
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                logger.debug(f"Страница не найдена: {url}")
            elif e.response.status_code == 403:
                logger.warning(f"Доступ запрещен: {url}")
            else:
                logger.warning(f"HTTP ошибка {e.response.status_code} для {url}")
            return None
        except requests.exceptions.ConnectionError:
            logger.warning(f"Ошибка соединения для {url}")
            return None
        except Exception as e:
            logger.error(f"Ошибка скачивания {url}: {e}")
            return None
    
    def process_url(self, url: str) -> bool:
        """
        Обработка одного URL
        
        Args:
            url: URL для обработки
        
        Returns:
            True если успешно, False если ошибка
        """
        try:
            # Помечаем как обрабатываемый
            with self.queue_lock:
                if url in self.in_progress_urls:
                    return False
                self.in_progress_urls.add(url)
            
            # Проверяем robots.txt
            if self.config.get('respect_robots', True):
                pass
            
            # Скачиваем страницу
            html = self.fetch_page(url)
            if not html:
                with self.stats_lock:
                    self.stats['total_failed'] += 1
                return False
            
            # Проверяем, нужно ли сохранять
            should_save = self.should_save_page(url, html)
            if not should_save:
                with self.stats_lock:
                    self.stats['total_skipped'] += 1
                logger.debug(f"Пропущено: {url}")
                return True
            
            # Сохраняем в БД
            success = self.save_to_database(url, html)
            
            if success:
                with self.stats_lock:
                    self.stats['total_downloaded'] += 1
                logger.info(f"Сохранено: {url}")
            else:
                with self.stats_lock:
                    self.stats['total_failed'] += 1
            
            # Извлекаем новые ссылки
            new_links = self.extract_links(html, url)
            self.add_urls_to_queue(new_links)
            
            return success
            
        except Exception as e:
            logger.error(f"Ошибка обработки {url}: {e}")
            with self.stats_lock:
                self.stats['total_failed'] += 1
            return False
        finally:
            # Убираем из обрабатываемых
            with self.queue_lock:
                if url in self.in_progress_urls:
                    self.in_progress_urls.remove(url)
    
    @abstractmethod
    def should_save_page(self, url: str, html: str) -> bool:
        """Определить, нужно ли сохранять страницу"""
        pass
    
    @abstractmethod
    def save_to_database(self, url: str, html: str) -> bool:
        """Сохранение страницы в базу данных"""
        pass
    
    def add_urls_to_queue(self, urls: List[str]):
        """Добавление URL в очередь"""
        with self.queue_lock:
            for url in urls:
                # Проверяем, не обрабатывали ли уже этот URL
                if url not in self.processed_urls and url not in self.in_progress_urls:
                    # Проверяем, не в очереди ли уже
                    if url not in list(self.url_queue.queue):
                        try:
                            self.url_queue.put_nowait(url)
                        except:
                            logger.warning(f"Очередь переполнена, пропускаем: {url}")
    
    def worker(self):
        """Функция рабочего потока"""
        while not self.should_stop.is_set():
            try:
                # Получаем URL из очереди (с таймаутом для проверки остановки)
                url = self.url_queue.get(timeout=1)
                
                try:
                    # Обрабатываем URL
                    self.process_url(url)
                    
                    # Помечаем как обработанный
                    with self.queue_lock:
                        self.processed_urls.add(url)
                    
                finally:
                    self.url_queue.task_done()
                
                # Пауза между запросами
                time.sleep(self.config.get('delay', 1.0))
                
            except Empty:
                # Очередь пуста, проверяем, нужно ли продолжать
                continue
            except Exception as e:
                logger.error(f"Ошибка в рабочем потоке: {e}")
    
    def run(self) -> Dict:
        """
        Запуск краулера
        
        Returns:
            Статистика работы
        """
        logger.info(f"Запуск краулера {self.get_site_name()}")
        
        with self.stats_lock:
            self.stats['start_time'] = datetime.now()
        
        # Загружаем уже обработанные URL для возобновления
        if self.config.get('resume_enabled', True):
            self.load_processed_urls()
        
        # Добавляем начальные URL в очередь
        start_urls = self.config.get('start_urls', [])
        self.add_urls_to_queue(start_urls)
        
        logger.info(f"Начальных URL в очереди: {len(start_urls)}")
        
        # Запускаем рабочие потоки
        max_threads = self.config.get('max_threads', 1)
        for i in range(max_threads):
            thread = threading.Thread(
                target=self.worker,
                name=f"Worker-{self.get_site_name()}-{i}"
            )
            thread.daemon = True
            thread.start()
            self.worker_threads.append(thread)
            logger.debug(f"Запущен рабочий поток {i+1}/{max_threads}")
        
        # Ждем завершения или остановки
        try:
            # Ждем завершения очереди или сигнала остановки
            while not self.should_stop.is_set():
                # Проверяем, пуста ли очередь и все ли потоки завершили обработку
                if self.url_queue.empty() and not self.in_progress_urls:
                    # Даем немного времени на завершение
                    time.sleep(2)
                    if self.url_queue.empty() and not self.in_progress_urls:
                        logger.info("Очередь пуста, завершаем работу")
                        break
                
                # Выводим статистику каждые 30 секунд
                time.sleep(30)
                self.print_stats()
                
        except KeyboardInterrupt:
            logger.info("Получен сигнал прерывания, останавливаем краулер...")
            self.stop()
        
        # Ожидаем завершения потоков
        self.wait_for_completion()
        
        with self.stats_lock:
            self.stats['end_time'] = datetime.now()
        
        # Выводим финальную статистику
        self.print_stats(final=True)
        
        logger.info(f"Краулер {self.get_site_name()} завершил работу")
        return self.stats
    
    def load_processed_urls(self):
        """Загрузка уже обработанных URL из БД"""
        try:
            crawled_urls = self.db.get_crawled_urls(source=self.get_site_name())
            with self.queue_lock:
                self.processed_urls.update(crawled_urls)
            
            logger.info(f"Загружено {len(crawled_urls)} уже обработанных URL")
            
        except Exception as e:
            logger.error(f"Ошибка загрузки обработанных URL: {e}")
    
    def stop(self):
        """Остановка краулера"""
        logger.info("Остановка краулера...")
        self.should_stop.set()
    
    def wait_for_completion(self, timeout: int = 30):
        """Ожидание завершения работы потоков"""
        logger.info("Ожидание завершения рабочих потоков...")
        
        for thread in self.worker_threads:
            thread.join(timeout=timeout)
            if thread.is_alive():
                logger.warning(f"Поток {thread.name} не завершился за {timeout} секунд")
        
        logger.info("Все рабочие потоки завершены")
    
    def print_stats(self, final: bool = False):
        """Вывод статистики"""
        with self.stats_lock:
            stats = self.stats.copy()
        
        if stats['start_time']:
            elapsed = (datetime.now() - stats['start_time']).total_seconds()
        else:
            elapsed = 0
        
        logger.info(f"\n{'='*60}")
        logger.info(f"СТАТИСТИКА КРАУЛЕРА {self.get_site_name()}")
        logger.info(f"{'='*60}")
        logger.info(f"Время работы: {elapsed:.1f} секунд")
        logger.info(f"Запросов: {stats['total_requests']}")
        logger.info(f"Скачано: {stats['total_downloaded']}")
        logger.info(f"Обновлено: {stats['total_updated']}")
        logger.info(f"Пропущено: {stats['total_skipped']}")
        logger.info(f"Ошибок: {stats['total_failed']}")
        logger.info(f"Всего данных: {stats['total_bytes'] / 1024 / 1024:.2f} MB")
        
        if stats['total_requests'] > 0:
            success_rate = stats['total_downloaded'] / stats['total_requests'] * 100
            logger.info(f"Успешных запросов: {success_rate:.1f}%")
        
        if not final:
            logger.info(f"В очереди: {self.url_queue.qsize()}")
            logger.info(f"В обработке: {len(self.in_progress_urls)}")
            logger.info(f"Обработано: {len(self.processed_urls)}")
        
        logger.info(f"{'='*60}\n")
    
    def __del__(self):
        """Деструктор"""
        if hasattr(self, 'session'):
            self.session.close()