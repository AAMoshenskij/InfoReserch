#!/usr/bin/env python3
"""
Краулер для сайта tula.kp.ru (Комсомольская правда - Тула)
Обновленная версия с исправлениями из рабочего краулера ЛР1
"""

import re
import logging
import time
import hashlib
import random
from typing import List, Dict, Optional
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import requests

from src.crawler.base_crawler import BaseCrawler
from src.utils.url_normalizer import normalizer
from src.utils.robots_checker import RobotsChecker

logger = logging.getLogger(__name__)

class KPCrawler(BaseCrawler):
    """Краулер для сайта Комсомольской правды (Тула)"""
    
    def __init__(self, config: Dict, db_handler, robots_checker: Optional[RobotsChecker] = None):
        super().__init__(config, db_handler)
        
        self.site_config = config
        self.base_url = config.get('base_url', 'https://www.tula.kp.ru')
        self.robots_checker = robots_checker
        
        # Паттерны для статей KP (из вашего рабочего кода)
        self.article_patterns = config.get('article_patterns', [
            r'/daily/\d+\.\d+/\d+/',
            r'/online/news/\d+/',
            r'/\d{4}/\d{2}/\d{2}/\d+/',
            r'/\d{7,}/'
        ])
        
        # Разделы сайта (из вашего рабочего кода)
        self.sections = config.get('start_urls', [
            "https://www.tula.kp.ru/",
            "https://www.tula.kp.ru/daily/",
            "https://www.tula.kp.ru/online/",
        ])
        
        # Дополнительные разделы для глубокого обхода
        self.additional_sections = [
            "/society/", "/politics/", "/economics/",
            "/sport/", "/culture/", "/health/", "/auto/",
            "/daily/", "/online/", "/photo/", "/video/",
            "/daily/euromaidan/", "/society/", "/daily/unrest/", "/stars/",
            "/daily/socialnaya-podderzhka-ot-gosudarstva/",
            "/daily/science/"
        ]
        
        self.max_pages = config.get('max_pages', 100)
        self.delay = config.get('delay', 3.0)
        
        logger.info(f"Инициализирован краулер для {self.base_url}")
    
    def get_site_name(self) -> str:
        return "Комсомольская правда - Тула"
    
    def fetch_page(self, url: str) -> Optional[str]:
        """
        Скачивание страницы с подробной отладкой
        """
        logger.info(f"DEBUG: Начинаю скачивание {url}")
        
        with self.stats_lock:
            self.stats['total_requests'] += 1
        
        try:
            start_time = time.time()
            
            # Используем заголовки из рабочего кода
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7',
                'Accept-Encoding': 'gzip, deflate',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Referer': 'https://www.google.com/'
            }
            
            logger.info(f"DEBUG: Отправляю запрос к {url}")
            response = requests.get(
                url,
                headers=headers,
                timeout=15,
                allow_redirects=True
            )
            
            logger.info(f"DEBUG: Ответ получен, статус: {response.status_code}")
            response.raise_for_status()
            
            # Проверяем content-type для отладки
            content_type = response.headers.get('content-type', '').lower()
            logger.info(f"DEBUG: Content-Type: {content_type}")
            logger.info(f"DEBUG: Размер ответа: {len(response.text)} символов")
            
            # Пробуем разные методы получения HTML
            html = response.text
            
            # Если ответ пустой или очень маленький
            if len(html) < 100:
                logger.warning(f"DEBUG: Слишком маленький ответ: {len(html)} символов")
                logger.info(f"DEBUG: Первые 500 символов ответа: {html[:500]}")
                return None
            
            # Проверяем, что это похоже на HTML
            if not ('<!DOCTYPE' in html or '<html' in html.lower() or '<!doctype' in html.lower()):
                logger.warning(f"DEBUG: Не похоже на HTML, первые 200 символов: {html[:200]}")
                # Но всё равно продолжаем - возможно это всё-таки HTML
            
            # Обновляем статистику
            with self.stats_lock:
                self.stats['total_bytes'] += len(html.encode('utf-8'))
            
            download_time = time.time() - start_time
            logger.info(f"DEBUG: Скачано успешно: {url} ({len(html)} байт, {download_time:.2f} сек)")
            
            return html
            
        except requests.exceptions.Timeout:
            logger.warning(f"Таймаут при скачивании {url}")
            return None
        except requests.exceptions.HTTPError as e:
            logger.warning(f"HTTP ошибка {e.response.status_code} для {url}")
            #logger.info(f"DEBUG: Заголовки ответа: {dict(e.response.headers)}")
            return None
        except Exception as e:
            logger.error(f"Ошибка скачивания {url}: {str(e)[:200]}")
            return None
        
    def process_url(self, url: str) -> bool:
        """
        Обработка одного URL с отладкой
        """
        logger.info(f"DEBUG: Начинаю обработку URL: {url}")
        
        try:
            # Помечаем как обрабатываемый
            with self.queue_lock:
                if url in self.in_progress_urls:
                    #logger.info(f"DEBUG: URL уже в обработке: {url}")
                    return False
                self.in_progress_urls.add(url)
            
            # Скачиваем страницу
            html = self.fetch_page(url)
            if not html:
                logger.info(f"DEBUG: Не удалось скачать {url}")
                with self.stats_lock:
                    self.stats['total_failed'] += 1
                return False
            
            #logger.info(f"DEBUG: HTML скачан, размер: {len(html)} символов")
            
            # Проверяем, нужно ли сохранять
            should_save = self.should_save_page(url, html)
            #logger.info(f"DEBUG: should_save_page вернул: {should_save} для {url}")
            
            if not should_save:
                with self.stats_lock:
                    self.stats['total_skipped'] += 1
                logger.info(f"DEBUG: Пропущено: {url}")
                
                # Но всё равно извлекаем ссылки
                new_links = self.extract_links(html, url)
                logger.info(f"DEBUG: Извлечено ссылок из {url}: {len(new_links)}")
                self.add_urls_to_queue(new_links)
                
                return True
            
            # Сохраняем в БД
            #logger.info(f"DEBUG: Пытаюсь сохранить {url} в БД")
            success = self.save_to_database(url, html)
            #logger.info(f"DEBUG: save_to_database вернул: {success} для {url}")
            
            if success:
                with self.stats_lock:
                    self.stats['total_downloaded'] += 1
                logger.info(f"DEBUG: Успешно сохранено: {url}")
            else:
                with self.stats_lock:
                    self.stats['total_failed'] += 1
            
            # Извлекаем новые ссылки
            logger.info(f"DEBUG: Извлекаю ссылки из {url}")
            new_links = self.extract_links(html, url)
            logger.info(f"DEBUG: Найдено {len(new_links)} новых ссылок")
            self.add_urls_to_queue(new_links)
            
            return success
            
        except Exception as e:
            logger.error(f"Ошибка обработки {url}: {e}", exc_info=True)
            with self.stats_lock:
                self.stats['total_failed'] += 1
            return False
        finally:
            # Убираем из обрабатываемых
            with self.queue_lock:
                if url in self.in_progress_urls:
                    self.in_progress_urls.remove(url)

    
    def extract_links(self, html: str, base_url: str) -> List[str]:
        """
        Извлечение ссылок из HTML (адаптировано из вашего FixedTulaKPCrawler)
        
        Args:
            html: HTML содержимое
            base_url: Базовый URL
        
        Returns:
            Список URL
        """
        try:
            soup = BeautifulSoup(html, 'html.parser')
            links = []
            
            # Ищем все ссылки
            for a in soup.find_all('a', href=True):
                href = a['href']
                
                if not href or href.startswith('#') or href.startswith('javascript:'):
                    continue
                
                # Создаем абсолютный URL
                if href.startswith('/'):
                    full_url = urljoin(self.base_url, href)
                elif href.startswith('http'):
                    full_url = href
                else:
                    full_url = urljoin(base_url, href)
                
                # Нормализуем
                normalized = normalizer.normalize(full_url)
                if not normalized:
                    continue
                
                # Проверяем домен
                if not self._is_allowed_domain(normalized):
                    continue
                
                # Проверяем, является ли статьей
                if self._is_article_url(normalized):
                    if normalized not in links:
                        links.append(normalized)
            
            logger.debug(f"Извлечено {len(links)} ссылок из {base_url}")
            return links
            
        except Exception as e:
            logger.error(f"Ошибка извлечения ссылок из {base_url}: {e}")
            return []
    
    def _is_allowed_domain(self, url: str) -> bool:
        """Проверка, принадлежит ли URL разрешенному домену"""
        try:
            domain = normalizer.extract_domain(url)
            allowed_domains = self.site_config.get('allowed_domains', [])
            
            if not allowed_domains:
                return 'kp.ru' in domain or 'tula.kp.ru' in domain
            
            for allowed in allowed_domains:
                if allowed in domain:
                    return True
            
            return False
            
        except:
            return False
    
    def _is_article_url(self, url: str) -> bool:
        """Проверка, является ли URL статьей (из вашего FixedTulaKPCrawler)"""
        try:
            # Приводим к нижнему регистру для проверки
            url_lower = url.lower()
            
            # Проверяем домен
            if 'tula.kp.ru' not in url_lower and 'kp.ru' not in url_lower:
                return False
            
            # Пропускаем ненужные URL (из вашего FixedTulaKPCrawler)
            excluded_patterns = [
                '/search/', '/tag/', '/category/', '/author/', '/user/',
                '/feed/', '/rss/', '/atom/', '/sitemap', '/robots.txt',
                '/wp-', '/admin/', '/login/', '/register/', '/account/',
                '.jpg', '.jpeg', '.png', '.gif', '.pdf', '.zip', '.rar',
                '/#', 'javascript:', 'mailto:', 'tel:', '?utm_',
                '/video/', '/photo/', '/gallery/', '/poll/', '/quiz/',
            ]
            
            for pattern in excluded_patterns:
                if pattern in url_lower:
                    return False
            
            # Проверяем паттерны статей
            for pattern in self.article_patterns:
                pattern_clean = pattern.strip("'\"")
                if re.search(pattern_clean, url):
                    return True
            
            # Дополнительные проверки: URL должен содержать цифры
            if re.search(r'/\d{5,}/', url):  # 5+ цифр подряд
                return True
            
            return False
            
        except Exception as e:
            logger.debug(f"Ошибка проверки URL {url}: {e}")
            return False
    
    def should_save_page(self, url: str, html: str) -> bool:
        """
        Определить, нужно ли сохранять страницу
        """
        logger.info(f"DEBUG: Проверяю should_save_page для {url}")
        
        try:
            # Проверяем, что это статья
            is_article = self._is_article_url(url)
            #logger.info(f"DEBUG: _is_article_url вернул: {is_article} для {url}")
            
            if not is_article:
                logger.info(f"DEBUG: Не статья, пропускаем: {url}")
                return False
            
            # Проверяем минимальный размер
            html_size = len(html)
            #logger.info(f"DEBUG: Размер HTML: {html_size} символов")
            
            if html_size < 1000:
                logger.warning(f"Слишком маленькая страница: {url} ({html_size} символов)")
                return False
            
            # Парсим для проверки
            soup = BeautifulSoup(html, 'html.parser')
            
            # Проверяем, что это статья (ищем заголовок или основной контент)
            title = soup.find('h1')
            #logger.info(f"DEBUG: Найден h1: {bool(title)}")
            
            if not title:
                # Пробуем другие теги заголовков
                title = soup.find(['title', 'h2', 'h3'])
                #logger.info(f"DEBUG: Найден альтернативный заголовок: {bool(title)}")
            
            if not title:
                logger.warning("Не найден заголовок, возможно не статья")
                # Но всё равно проверяем наличие текста
            
            # Проверяем наличие текста
            text_content = soup.get_text(strip=True)
            text_size = len(text_content)
            logger.info(f"DEBUG: Размер текста: {text_size} символов")
            
            if text_size < 500:
                logger.warning(f"Слишком мало текста: {url} ({text_size} символов)")
                return False
            
            #logger.info(f"DEBUG: should_save_page разрешает сохранение {url}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка проверки страницы {url}: {e}")
            return False
    
    def save_to_database(self, url: str, html: str) -> bool:
        """
        Сохранение страницы в базу данных
        """
        try:
            # Проверяем robots.txt
            ignore_robots = self.site_config.get('ignore_robots', False)
            respect_robots = self.site_config.get('respect_robots', True)
            
            if self.robots_checker and respect_robots and not ignore_robots:
                if not self.robots_checker.can_fetch(url):
                    logger.info(f"Robots.txt запрещает: {url}")
                    return False
            
            # Вычисляем хэш контента
            content_hash = hashlib.md5(html.encode('utf-8')).hexdigest()
            
            # Проверяем существующий документ
            existing = self.db.get_document_by_url(url)
            
            if existing:
                # Проверяем изменения
                if existing.get('content_hash') == content_hash:
                    logger.debug(f"Документ не изменился: {url}")
                    return False
                else:
                    # Обновляем
                    update_data = {
                        'url': url,
                        'html': html,
                        'content_hash': content_hash,
                        'content_length': len(html),
                        'updated_at': time.time(),
                        'last_checked': time.time(),
                        'update_count': existing.get('update_count', 0) + 1
                    }
                    
                    success = self.db.update_document(url, html, update_data)
                    if success:
                        logger.info(f"Обновлен документ: {url}")
                        return True
                    else:
                        logger.error(f"Ошибка обновления: {url}")
                        return False
            else:
                # Создаем новый
                document = {
                    'url': url,
                    'html': html,
                    'source': self.get_site_name(),
                    'content_hash': content_hash,
                    'content_length': len(html),
                    'crawled_at': time.time(),
                    'updated_at': time.time(),
                    'last_checked': time.time(),
                    'status': 'crawled',
                    'update_count': 0
                }
                
                success = self.db.save_document(document)
                if success:
                    logger.info(f"Сохранен новый документ: {url}")
                    return True
                else:
                    logger.error(f"Ошибка сохранения: {url}")
                    return False
                
        except Exception as e:
            logger.error(f"Ошибка сохранения в БД {url}: {e}")
            return False
    
    def run(self) -> Dict:
        """
        Запуск краулера
        """
        logger.info(f"Запуск краулера {self.get_site_name()}")
        
        # Возобновление работы
        if self.site_config.get('resume_enabled', True):
            crawled_urls = self.db.get_crawled_urls(source=self.get_site_name())
            self.processed_urls.update(crawled_urls)
            logger.info(f"Загружено {len(crawled_urls)} уже скачанных URL")
        
        # Добавляем начальные URL
        for url in self.sections:
            if url not in self.processed_urls and url not in self.in_progress_urls:
                self.add_urls_to_queue([url])
        
        logger.info(f"Начальных URL в очереди: {len(self.sections)}")
        logger.info(f"Максимум страниц: {self.max_pages}")
        
        # Запускаем основной цикл
        return super().run()