#!/usr/bin/env python3
"""
Парсер для сайта RG62.iNFO
Упрощенная версия
"""

import re
import logging
from typing import Dict, Optional, Tuple
from bs4 import BeautifulSoup

from base_parser import BaseParser

logger = logging.getLogger(__name__)

class RG62Parser(BaseParser):
    """Парсер для сайта RG62.iNFO"""
    
    def __init__(self, html_content: str = None, file_path: str = None):
        super().__init__(html_content, file_path)
    
    def extract_title(self) -> str:
        """Извлечение заголовка статьи"""
        # Способ 1: Ищем h1
        h1_tags = self.soup.find_all('h1')
        for h1 in h1_tags:
            text = h1.get_text(strip=True)
            if text and len(text) > 5:
                return text
        
        # Способ 2: Ищем в title
        title_tag = self.soup.find('title')
        if title_tag:
            text = title_tag.get_text(strip=True)
            if text and len(text) > 5:
                return text
        
        return "Заголовок не найден"
    
    def extract_text(self) -> str:
        """Извлечение основного текста статьи"""
        try:
            # Простой подход: извлекаем весь текст и фильтруем
            text = self.soup.get_text(separator='\n', strip=True)
            
            # Разделяем на строки
            lines = text.split('\n')
            
            # Фильтруем строки
            filtered_lines = []
            for line in lines:
                line = line.strip()
                if len(line) < 20:
                    continue
                
                # Пропускаем технические строки
                if any(x in line.lower() for x in [
                    'реклама', 'подпишитесь', 'читайте также', 
                    'источник:', 'фото:', 'видео:', 'фотобанк:',
                    'document.write', 'function(', 'var ', 'const ',
                    '©', 'все права защищены', 'политика конфиденциальности'
                ]):
                    continue
                
                # Пропускаем строки состоящие в основном из пунктуации
                if sum(1 for c in line if c.isalnum()) < len(line) * 0.3:
                    continue
                
                filtered_lines.append(line)
            
            # Объединяем
            return '\n\n'.join(filtered_lines)
            
        except Exception as e:
            logger.error(f"Ошибка извлечения текста: {e}")
            return ""
    
    def extract_date(self) -> str:
        """Извлечение даты публикации"""
        # Способ 1: Ищем в мета-тегах
        meta_date = self.soup.find('meta', {'property': 'article:published_time'})
        if meta_date and meta_date.get('content'):
            return meta_date['content']
        
        # Способ 2: Ищем в тексте по паттернам
        date_patterns = [
            r'\d{1,2}\s+[а-яА-Я]+\s+\d{4}',
            r'\d{1,2}\.\d{1,2}\.\d{4}',
            r'\d{4}-\d{2}-\d{2}',
        ]
        
        text_content = self.soup.get_text()
        for pattern in date_patterns:
            match = re.search(pattern, text_content)
            if match:
                return match.group()
        
        return "Дата не найдена"