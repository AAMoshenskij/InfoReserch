#!/usr/bin/env python3
"""
Базовый класс для всех парсеров
"""

import re
import logging
from abc import ABC, abstractmethod
from typing import Dict, Optional, List
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

class BaseParser(ABC):
    """Базовый класс парсера для извлечения текста из HTML"""
    
    def __init__(self, html_content: str = None, file_path: str = None):
        """
        Инициализация парсера
        
        Args:
            html_content: HTML контент как строка
            file_path: Путь к файлу с HTML
        """
        if file_path:
            with open(file_path, 'r', encoding='utf-8') as f:
                self.html_content = f.read()
        elif html_content:
            self.html_content = html_content
        else:
            raise ValueError("Нужно предоставить либо html_content, либо file_path")
        
        self.soup = BeautifulSoup(self.html_content, 'html.parser')
        self._clean_html()
    
    def _clean_html(self):
        """Очистка HTML от ненужных элементов"""
        # Удаляем скрипты, стили и другие ненужные элементы
        for element in self.soup.find_all(['script', 'style', 'iframe', 'noscript']):
            element.decompose()
        
        # Удаляем комментарии
        comments = self.soup.find_all(string=lambda text: isinstance(text, str) and text.strip().startswith('<!--'))
        for comment in comments:
            comment.extract()
    
    @abstractmethod
    def extract_title(self) -> str:
        """Извлечение заголовка статьи"""
        pass
    
    @abstractmethod
    def extract_text(self) -> str:
        """Извлечение основного текста статьи"""
        pass
    
    @abstractmethod
    def extract_date(self) -> str:
        """Извлечение даты публикации"""
        pass
    
    def extract_metadata(self) -> Dict:
        """Извлечение всех метаданных"""
        text = self.extract_text()  # Получаем базовый текст
        cleaned_text = self._clean_extracted_text(text)  # Очищаем его
        
        return {
            'title': self.extract_title(),
            'text': cleaned_text,  # Используем очищенный текст
            'date': self.extract_date(),
            'author': self.extract_author(),
            'description': self.extract_description(),
            'keywords': self.extract_keywords(),
            'url': self.extract_url(),
            'word_count': self.count_words(cleaned_text),
            'char_count': len(cleaned_text),
        }
    
    def _clean_extracted_text(self, text: str, min_paragraph_length: int = 50) -> str:
        """
        Очистка извлеченного текста
        
        Args:
            text: Исходный текст
            min_paragraph_length: Минимальная длина параграфа
        
        Returns:
            Очищенный текст
        """
        if not text:
            return ""
        
        # Разделяем на параграфы
        paragraphs = text.split('\n\n')
        
        # Фильтруем
        filtered_paragraphs = []
        for para in paragraphs:
            # Удаляем лишние пробелы
            para = re.sub(r'\s+', ' ', para).strip()
            
            # Пропускаем слишком короткие
            if len(para) < min_paragraph_length:
                continue
            
            # Пропускаем параграфы с рекламой
            para_lower = para.lower()
            if any(word in para_lower for word in ['реклама', 'подпишись', 'читайте также', 'источник:', 'фото:']):
                continue
            
            filtered_paragraphs.append(para)
        
        return '\n\n'.join(filtered_paragraphs)
    
    def extract_author(self) -> str:
        """Извлечение автора (базовая реализация)"""
        # Проверяем мета-теги
        meta_author = self.soup.find('meta', attrs={'name': 'author'})
        if meta_author and meta_author.get('content'):
            return meta_author['content'].strip()
        
        # Ищем в тексте по паттернам
        patterns = [
            r'Автор:\s*(.+)',
            r'Текст:\s*(.+)',
            r'Фото:\s*(.+)',
        ]
        
        text_content = self.soup.get_text()
        for pattern in patterns:
            match = re.search(pattern, text_content)
            if match:
                return match.group(1).strip()
        
        return "Автор не указан"
    
    def extract_description(self) -> str:
        """Извлечение описания (базовая реализация)"""
        # Проверяем мета-теги
        meta_desc = self.soup.find('meta', attrs={'name': 'description'})
        if meta_desc and meta_desc.get('content'):
            return meta_desc['content'].strip()
        
        meta_og_desc = self.soup.find('meta', property='og:description')
        if meta_og_desc and meta_og_desc.get('content'):
            return meta_og_desc['content'].strip()
        
        return ""
    
    def extract_keywords(self) -> List[str]:
        """Извлечение ключевых слов (базовая реализация)"""
        meta_keywords = self.soup.find('meta', attrs={'name': 'keywords'})
        if meta_keywords and meta_keywords.get('content'):
            keywords = meta_keywords['content'].split(',')
            return [k.strip() for k in keywords if k.strip()]
        
        return []
    
    def extract_url(self) -> str:
        """Извлечение канонического URL (базовая реализация)"""
        canonical = self.soup.find('link', rel='canonical')
        if canonical and canonical.get('href'):
            return canonical['href']
        
        meta_url = self.soup.find('meta', property='og:url')
        if meta_url and meta_url.get('content'):
            return meta_url['content']
        
        return ""
    
    def count_words(self, text: str) -> int:
        """Подсчет слов в тексте"""
        if not text:
            return 0
        words = re.findall(r'\b\w+\b', text)
        return len(words)
    
    def save_as_text(self, output_file: str, include_metadata: bool = True):
        """Сохранение статьи в текстовый файл"""
        data = self.extract_metadata()
        
        with open(output_file, 'w', encoding='utf-8') as f:
            if include_metadata:
                f.write(f"ЗАГОЛОВОК: {data['title']}\n")
                f.write(f"ДАТА: {data['date']}\n")
                f.write(f"АВТОР: {data['author']}\n")
                f.write(f"URL: {data['url']}\n")
                f.write(f"ОПИСАНИЕ: {data['description']}\n")
                f.write(f"КЛЮЧЕВЫЕ СЛОВА: {', '.join(data['keywords'])}\n")
                f.write(f"КОЛИЧЕСТВО СЛОВ: {data['word_count']}\n")
                f.write(f"КОЛИЧЕСТВО СИМВОЛОВ: {data['char_count']}\n")
                f.write("\n" + "="*80 + "\n\n")
            
            f.write(data['text'])
        
        logger.info(f"Статья сохранена в {output_file}")
        return output_file
    
    def get_clean_text(self, min_paragraph_length: int = 50) -> str:
        """
        Получение чистого текста с фильтрацией
        
        Args:
            min_paragraph_length: Минимальная длина параграфа
        
        Returns:
            Очищенный текст
        """
        # Получаем базовый текст
        text = self.extract_text()
        
        # Очищаем его
        return self._clean_extracted_text(text, min_paragraph_length)