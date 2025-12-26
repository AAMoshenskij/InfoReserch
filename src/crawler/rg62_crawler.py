#!/usr/bin/env python3
"""
Краулер для сайта RG62.iNFO
"""

import re
import logging
import time
import hashlib
from typing import List, Dict, Optional, Set
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import requests

from src.crawler.base_crawler import BaseCrawler
from src.utils.url_normalizer import normalizer
from src.utils.robots_checker import RobotsChecker

logger = logging.getLogger(__name__)

class RG62Crawler(BaseCrawler):
    """Краулер для сайта RG62.iNFO"""
    
    def __init__(self, config: Dict, db_handler, robots_checker: Optional[RobotsChecker] = None):
        super().__init__(config, db_handler)
        
        self.site_config = config
        self.base_url = config.get('base_url', 'https://rg62.info')
        self.robots_checker = robots_checker
        
        # Паттерны для статей
        self.article_patterns = config.get('article_patterns', [
            r'/novosti/',
            r'/news/',
            r'/\d{4}/\d{2}/\d{2}/'
        ])
        
        # Разделы для обхода
        self.sections = config.get('start_urls', [
            "https://rg62.info/novosti/",
            "https://rg62.info/news/",
            "https://rg62.info/intervyu/",
            "https://rg62.info/news/buisness/",
            "https://rg62.info/avto/",
            "https://rg62.info/novosti/afisha/",
            "https://rg62.info/vybor-redakczii/obshhestvo-vybor-redakczii/",
            "https://rg62.info/vybor-redakczii/kultura-vybor-redakczii/",
            "https://rg62.info/vybor-redakczii/mediczina/",
            "https://rg62.info/vybor-redakczii/obrazovanie-vybor-redakczii/",
            "https://rg62.info/vybor-redakczii/eda/",
            "https://rg62.info/istoriya/",
            "https://rg62.info/rassledovaniya-org/",
            "https://rg62.info/agrarniy-sector/",
            "https://rg62.info/vybor-redakczii/ekonomika-i-biznes/",
            "https://rg62.info/pravoslavie/",
            "https://rg62.info/analitika/",
            "https://rg62.info/novosti/obshhestvo/",
            "https://rg62.info/novosti/proisshestviya/",
            "https://rg62.info/novosti/politika/",
            "https://rg62.info/novosti/ekonomika/",
            "https://rg62.info/nedvizhimost/",
            "https://rg62.info/novosti/biznes/",
            "https://rg62.info/novosti/kultura/",
            "https://rg62.info/novosti/sport/"
        ])
        
        # Максимальное количество страниц
        self.max_pages = config.get('max_pages', 100)
        
        # Задержка между запросами
        self.delay = config.get('delay', 2.0)
        
        logger.info(f"Инициализирован краулер для {self.base_url}")
    
    def get_site_name(self) -> str:
        return "RG62.iNFO"
    
    def extract_links(self, html: str, base_url: str) -> List[str]:
        """
        Извлечение ссылок из HTML
        
        Args:
            html: HTML содержимое
            base_url: Базовый URL для разрешения относительных ссылок
        
        Returns:
            Список URL
        """
        try:
            soup = BeautifulSoup(html, 'html.parser')
            links = []
            
            # Ищем все ссылки
            for a in soup.find_all('a', href=True):
                href = a['href']
                
                # Пропускаем пустые и якорные ссылки
                if not href or href.startswith('#') or href.startswith('javascript:'):
                    continue
                
                # Создаем абсолютный URL
                if href.startswith('/'):
                    full_url = urljoin(self.base_url, href)
                elif href.startswith('http'):
                    full_url = href
                else:
                    full_url = urljoin(base_url, href)
                
                # Нормализуем URL
                normalized = normalizer.normalize(full_url)
                if not normalized:
                    continue
                
                # Проверяем, что URL принадлежит нужному домену
                if not self._is_allowed_domain(normalized):
                    continue
                
                # Проверяем, является ли URL статьей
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
            
            # Если список разрешенных доменов пуст, разрешаем все с базового домена
            if not allowed_domains:
                return self.base_url in url
            
            # Проверяем, содержится ли домен в разрешенных
            for allowed in allowed_domains:
                if allowed in domain:
                    return True
            
            return False
            
        except:
            return False
    
    def _is_article_url(self, url: str) -> bool:
        """Проверка, является ли URL статьей"""
        try:
            # Проверяем по паттернам
            for pattern in self.article_patterns:
                # Убираем одинарные кавычки из паттерна если они есть
                pattern_clean = pattern.strip("'\"")
                if re.search(pattern_clean, url):
                    return True
            
            # Дополнительные проверки
            if re.search(r'\.html$', url) and not re.search(r'index\.html$', url):
                return True
            
            # URL должен содержать цифры (ID статьи)
            if re.search(r'\d{4,}', url):
                return True
            
            return False
            
        except Exception as e:
            logger.debug(f"Ошибка проверки URL {url}: {e}")
            return False
    
    def should_save_page(self, url: str, html: str) -> bool:
        """
        Определить, нужно ли сохранять страницу
        
        Args:
            url: URL страницы
            html: HTML содержимое
        
        Returns:
            True если нужно сохранить, False если нет
        """
        try:
            # Проверяем, что это статья
            if not self._is_article_url(url):
                logger.debug(f"Не статья, пропускаем: {url}")
                return False
            
            # Проверяем минимальный размер
            if len(html) < 1000:
                logger.debug(f"Слишком маленькая страница: {url} ({len(html)} символов)")
                return False
            
            # Проверяем, что есть контент (не только шаблон)
            soup = BeautifulSoup(html, 'html.parser')
            text_content = soup.get_text(strip=True)
            if len(text_content) < 500:
                logger.debug(f"Слишком мало текста: {url} ({len(text_content)} символов)")
                return False
            
            # Ищем заголовок
            title = soup.find('h1') or soup.find('title')
            if not title or not title.get_text(strip=True):
                logger.debug(f"Нет заголовка: {url}")
                # Но всё равно сохраняем, если есть достаточно текста
            
            return True
            
        except Exception as e:
            logger.error(f"Ошибка проверки страницы {url}: {e}")
            return False
    
    def save_to_database(self, url: str, html: str) -> bool:
        """
        Сохранение страницы в базу данных
        
        Args:
            url: URL страницы
            html: HTML содержимое
        
        Returns:
            True если успешно, False если ошибка
        """
        try:
            # ПРОВЕРЯЕМ ignore_robots флаг
            ignore_robots = self.site_config.get('ignore_robots', False)
            respect_robots = self.site_config.get('respect_robots', True)
            
             # Проверяем robots.txt только если нужно
            if self.robots_checker and respect_robots and not ignore_robots:
                if not self.robots_checker.can_fetch(url):
                    logger.info(f"Robots.txt запрещает: {url}")
                    return False
            
            # Вычисляем хэш контента для проверки изменений
            content_hash = hashlib.md5(html.encode('utf-8')).hexdigest()
            
            # Проверяем, есть ли уже такой документ
            existing = self.db.get_document_by_url(url)
            
            if existing:
                # Проверяем, изменился ли контент
                if existing.get('content_hash') == content_hash:
                    logger.debug(f"Документ не изменился: {url}")
                    return False
                else:
                    # Обновляем документ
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
                        logger.error(f"Ошибка обновления документа: {url}")
                        return False
            else:
                # Создаем новый документ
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
                    logger.error(f"Ошибка сохранения документа: {url}")
                    return False
                
        except Exception as e:
            logger.error(f"Ошибка сохранения в БД {url}: {e}")
            return False
    
    def run(self) -> Dict:
        """
        Запуск краулера
        
        Returns:
            Статистика работы
        """
        logger.info(f"Запуск краулера {self.get_site_name()}")
        
        # Получаем уже скачанные URL для возобновления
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