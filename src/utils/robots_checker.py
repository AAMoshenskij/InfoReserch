#!/usr/bin/env python3
"""
Модуль для проверки robots.txt
"""

import urllib.robotparser
from urllib.parse import urlparse
import requests
import time
import logging
from typing import Optional, Dict
from dataclasses import dataclass
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

@dataclass
class RobotsCacheEntry:
    """Запись кэша robots.txt"""
    parser: urllib.robotparser.RobotFileParser
    last_updated: datetime
    ttl: int = 3600  # Время жизни кэша в секундах (1 час)

class RobotsChecker:
    """Класс для проверки robots.txt с кэшированием"""
    
    def __init__(self, user_agent: str = "*"):
        self.user_agent = user_agent
        self.cache: Dict[str, RobotsCacheEntry] = {}
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': user_agent
        })
    
    def can_fetch(self, url: str, user_agent: Optional[str] = None) -> bool:
        """
        Проверяет, можно ли скачивать указанный URL
        """
        try:
            parsed = urlparse(url)
            site = f"{parsed.scheme}://{parsed.netloc}/"
            
            # Получаем парсер из кэша или загружаем
            parser = self._get_parser(site)
            if not parser:
                logger.debug(f"Не удалось получить парсер robots.txt для {site}")
                return True
            
            # Проверяем разрешение
            agent = user_agent or self.user_agent
            can_fetch_result = parser.can_fetch(agent, url)
            
            # Отладка
            logger.debug(f"Robots.txt check: URL={url}, CanFetch={can_fetch_result}")
            
            return can_fetch_result
            
        except Exception as e:
            logger.error(f"Ошибка проверки robots.txt для {url}: {e}")
            return True  # В случае ошибки разрешаем
    
    def _get_parser(self, site: str) -> Optional[urllib.robotparser.RobotFileParser]:
        """Получить парсер robots.txt (с кэшированием)"""
        try:
            # Проверяем кэш
            if site in self.cache:
                entry = self.cache[site]
                if datetime.now() - entry.last_updated < timedelta(seconds=entry.ttl):
                    return entry.parser
                else:
                    logger.debug(f"Кэш robots.txt для {site} устарел, обновляем")
            
            # Загружаем robots.txt
            parser = self._load_robots_txt(site)
            if parser:
                self.cache[site] = RobotsCacheEntry(
                    parser=parser,
                    last_updated=datetime.now()
                )
            
            return parser
            
        except Exception as e:
            logger.error(f"Ошибка получения парсера для {site}: {e}")
            return None
    
    def _load_robots_txt(self, site: str) -> Optional[urllib.robotparser.RobotFileParser]:
        """Загрузить и распарсить robots.txt"""
        robots_url = f"{site}robots.txt"
        
        try:
            # Пробуем скачать robots.txt
            response = self.session.get(
                robots_url,
                timeout=10,
                allow_redirects=True
            )
            
            if response.status_code == 200:
                # Создаем парсер
                rp = urllib.robotparser.RobotFileParser()
                rp.parse(response.text.splitlines())
                
                # Устанавливаем URL для разрешения относительных путей
                rp.set_url(robots_url)
                
                logger.info(f"Загружен robots.txt для {site}")
                return rp
            elif response.status_code == 404:
                logger.info(f"Robots.txt не найден для {site}")
                # Создаем пустой парсер, который всё разрешает
                rp = urllib.robotparser.RobotFileParser()
                rp.parse([])
                return rp
            else:
                logger.warning(f"Ошибка {response.status_code} при загрузке robots.txt для {site}")
                return None
                
        except requests.exceptions.Timeout:
            logger.warning(f"Таймаут при загрузке robots.txt для {site}")
            return None
        except requests.exceptions.ConnectionError:
            logger.warning(f"Ошибка соединения при загрузке robots.txt для {site}")
            return None
        except Exception as e:
            logger.error(f"Ошибка загрузки robots.txt для {site}: {e}")
            return None
    
    def get_crawl_delay(self, site: str, user_agent: Optional[str] = None) -> float:
        """
        Получить рекомендуемую задержку между запросами из robots.txt
        
        Args:
            site: URL сайта (например, "https://example.com/")
            user_agent: User-Agent для проверки
        
        Returns:
            Рекомендуемая задержка в секундах, 0 если не указана
        """
        try:
            parser = self._get_parser(site)
            if not parser:
                return 0
            
            agent = user_agent or self.user_agent
            delay = parser.crawl_delay(agent)
            
            if delay is not None:
                return float(delay)
            return 0
            
        except Exception as e:
            logger.error(f"Ошибка получения crawl delay для {site}: {e}")
            return 0
    
    def get_sitemap_urls(self, site: str) -> list:
        """
        Получить URL sitemap из robots.txt
        
        Args:
            site: URL сайта
        
        Returns:
            Список URL sitemap
        """
        try:
            parser = self._get_parser(site)
            if not parser:
                return []
            
            return parser.site_maps()
            
        except Exception as e:
            logger.error(f"Ошибка получения sitemap для {site}: {e}")
            return []
    
    def clear_cache(self):
        """Очистить кэш robots.txt"""
        self.cache.clear()
        logger.info("Кэш robots.txt очищен")