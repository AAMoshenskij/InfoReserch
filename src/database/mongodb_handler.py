#!/usr/bin/env python3
"""
Модуль для работы с MongoDB
"""

from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, ConnectionFailure
from pymongo.collection import Collection
from pymongo.database import Database
from typing import Dict, List, Optional, Any
import logging
from datetime import datetime, timedelta
import hashlib
import zlib
import pickle
import time

logger = logging.getLogger(__name__)

class MongoDBHandler:
    """Обработчик MongoDB для поискового робота"""
    
    def __init__(self, config: Dict):
        """
        Инициализация подключения к MongoDB
        
        Args:
            config: Конфигурация MongoDB
        """
        self.config = config
        self.client: Optional[MongoClient] = None
        self.db: Optional[Database] = None
        self.collection: Optional[Collection] = None
        
        self._connect()
        self._setup_indexes()
    
    def _connect(self):
        """Установка соединения с MongoDB"""
        try:
            # Формируем строку подключения
            connection_string = self._build_connection_string()
            
            # Подключаемся
            self.client = MongoClient(
                connection_string,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=5000
            )
            
            # Проверяем подключение
            self.client.admin.command('ping')
            
            # Выбираем базу данных и коллекцию
            self.db = self.client[self.config['database']]
            self.collection = self.db[self.config['collection']]
            
            logger.info(f"Подключено к MongoDB: {self.config['host']}:{self.config['port']}")
            logger.info(f"База данных: {self.config['database']}")
            logger.info(f"Коллекция: {self.config['collection']}")
            
        except ConnectionFailure as e:
            logger.error(f"Ошибка подключения к MongoDB: {e}")
            raise
        except Exception as e:
            logger.error(f"Непредвиденная ошибка при подключении: {e}")
            raise
    
    def _build_connection_string(self) -> str:
        """Построение строки подключения"""
        host = self.config.get('host', 'localhost')
        port = self.config.get('port', 27017)
        username = self.config.get('username', '')
        password = self.config.get('password', '')
        
        if username and password:
            return f"mongodb://{username}:{password}@{host}:{port}/"
        else:
            return f"mongodb://{host}:{port}/"
    
    def _setup_indexes(self):
        """Создание индексов для оптимизации"""
        try:
            # Уникальный индекс по URL
            self.collection.create_index([('url', 1)], unique=True, name='url_index')
            
            # Индекс по источнику для фильтрации
            self.collection.create_index([('source', 1)], name='source_index')
            
            # Индекс по времени скачивания для сортировки
            self.collection.create_index([('crawled_at', -1)], name='crawled_at_index')
            
            # Индекс по времени обновления
            self.collection.create_index([('updated_at', -1)], name='updated_at_index')
            
            # Индекс по хэшу контента для поиска дубликатов
            self.collection.create_index([('content_hash', 1)], name='content_hash_index')
            
            # Индекс по статусу скачивания
            self.collection.create_index([('status', 1)], name='status_index')
            
            logger.info("Индексы MongoDB созданы")
            
        except Exception as e:
            logger.error(f"Ошибка создания индексов: {e}")
    
    def save_document(self, url: str, html: str, source: str, 
                      metadata: Optional[Dict] = None) -> bool:
        """
        Сохранение документа в БД
        
        Args:
            url: URL документа
            html: HTML содержимое
            source: Источник (название сайта)
            metadata: Дополнительные метаданные
        
        Returns:
            True если успешно, False если ошибка
        """
        try:
            # Подготавливаем документ
            document = self._prepare_document(url, html, source, metadata)
            
            # Пробуем вставить
            result = self.collection.insert_one(document)
            
            logger.debug(f"Документ сохранен: {url} (ID: {result.inserted_id})")
            return True
            
        except DuplicateKeyError:
            # Документ уже существует, обновляем
            return self.update_document(url, html, metadata)
        except Exception as e:
            logger.error(f"Ошибка сохранения документа {url}: {e}")
            return False
    
    def update_document(self, url: str, html: str, 
                        metadata: Optional[Dict] = None) -> bool:
        """
        Обновление существующего документа
        
        Args:
            url: URL документа
            html: Новое HTML содержимое
            metadata: Дополнительные метаданные
        
        Returns:
            True если успешно, False если ошибка
        """
        try:
            # Получаем существующий документ
            existing = self.collection.find_one({'url': url})
            if not existing:
                logger.warning(f"Документ для обновления не найден: {url}")
                return False
            
            # Проверяем, изменился ли контент
            new_hash = self._calculate_content_hash(html)
            if existing.get('content_hash') == new_hash:
                logger.debug(f"Документ не изменился: {url}")
                # Обновляем только метаданные и время проверки
                update_data = {
                    'updated_at': datetime.now(),
                    'last_checked': datetime.now()
                }
                if metadata:
                    update_data['metadata'] = {**existing.get('metadata', {}), **metadata}
            else:
                # Контент изменился, полное обновление
                update_data = self._prepare_update_data(url, html, existing.get('source', ''), metadata)
                update_data['update_count'] = existing.get('update_count', 0) + 1
                logger.info(f"Документ обновлен: {url}")
            
            # Выполняем обновление
            result = self.collection.update_one(
                {'url': url},
                {'$set': update_data}
            )
            
            return result.modified_count > 0
            
        except Exception as e:
            logger.error(f"Ошибка обновления документа {url}: {e}")
            return False
    
    def _prepare_document(self, url: str, html: str, source: str, 
                          metadata: Optional[Dict]) -> Dict:
        """Подготовка документа для сохранения"""
        now = datetime.now()
        
        # Сжимаем HTML если нужно
        if len(html) > 1024 * 1024:  # > 1MB
            html_compressed = zlib.compress(html.encode('utf-8'))
            is_compressed = True
        else:
            html_compressed = html
            is_compressed = False
        
        document = {
            'url': url,
            'html': html_compressed if is_compressed else html,
            'html_compressed': is_compressed,
            'source': source,
            'content_hash': self._calculate_content_hash(html),
            'content_length': len(html),
            'crawled_at': now,
            'updated_at': now,
            'last_checked': now,
            'status': 'crawled',
            'update_count': 0,
            'metadata': metadata or {},
            'version': 1
        }
        
        return document
    
    def _prepare_update_data(self, url: str, html: str, source: str,
                            metadata: Optional[Dict]) -> Dict:
        """Подготовка данных для обновления"""
        now = datetime.now()
        
        # Сжимаем HTML если нужно
        if len(html) > 1024 * 1024:  # > 1MB
            html_compressed = zlib.compress(html.encode('utf-8'))
            is_compressed = True
        else:
            html_compressed = html
            is_compressed = False
        
        update_data = {
            'html': html_compressed if is_compressed else html,
            'html_compressed': is_compressed,
            'content_hash': self._calculate_content_hash(html),
            'content_length': len(html),
            'updated_at': now,
            'last_checked': now,
            'status': 'updated',
        }
        
        if metadata:
            update_data['metadata'] = metadata
        
        return update_data
    
    def _calculate_content_hash(self, content: str) -> str:
        """Вычисление хэша контента"""
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    def get_document_by_url(self, url: str) -> Optional[Dict]:
        """Получить документ по URL"""
        try:
            document = self.collection.find_one({'url': url})
            if document and document.get('html_compressed'):
                # Распаковываем сжатый HTML
                document['html'] = zlib.decompress(document['html']).decode('utf-8')
                document['html_compressed'] = False
            return document
        except Exception as e:
            logger.error(f"Ошибка получения документа {url}: {e}")
            return None
    
    def get_crawled_urls(self, source: Optional[str] = None, 
                         limit: int = 0) -> List[str]:
        """Получить список уже скачанных URL"""
        try:
            query = {'status': {'$in': ['crawled', 'updated']}}
            if source:
                query['source'] = source
            
            cursor = self.collection.find(
                query,
                {'url': 1}
            )
            
            if limit > 0:
                cursor = cursor.limit(limit)
            
            return [doc['url'] for doc in cursor]
            
        except Exception as e:
            logger.error(f"Ошибка получения списка URL: {e}")
            return []
    
    def get_urls_to_recheck(self, older_than_hours: int = 24, 
                            limit: int = 100) -> List[Dict]:
        """Получить URL для повторной проверки"""
        try:
            cutoff_time = datetime.now() - timedelta(hours=older_than_hours)
            
            cursor = self.collection.find(
                {
                    'last_checked': {'$lt': cutoff_time},
                    'status': {'$in': ['crawled', 'updated']}
                },
                {'url': 1, 'source': 1, 'last_checked': 1}
            ).limit(limit)
            
            return list(cursor)
            
        except Exception as e:
            logger.error(f"Ошибка получения URL для проверки: {e}")
            return []
    
    def get_statistics(self) -> Dict:
        """Получить статистику по базе данных"""
        try:
            stats = {
                'total_documents': self.collection.count_documents({}),
                'by_source': {},
                'by_status': {},
                'total_size_mb': 0,
                'oldest_document': None,
                'newest_document': None
            }
            
            # Статистика по источникам
            pipeline = [
                {'$group': {
                    '_id': '$source',
                    'count': {'$sum': 1},
                    'total_size': {'$sum': '$content_length'}
                }}
            ]
            
            for result in self.collection.aggregate(pipeline):
                stats['by_source'][result['_id']] = {
                    'count': result['count'],
                    'size_mb': result['total_size'] / (1024 * 1024)
                }
            
            # Статистика по статусам
            pipeline = [
                {'$group': {
                    '_id': '$status',
                    'count': {'$sum': 1}
                }}
            ]
            
            for result in self.collection.aggregate(pipeline):
                stats['by_status'][result['_id']] = result['count']
            
            # Самая старая и новая запись
            oldest = self.collection.find_one({}, sort=[('crawled_at', 1)])
            newest = self.collection.find_one({}, sort=[('crawled_at', -1)])
            
            if oldest:
                stats['oldest_document'] = oldest.get('crawled_at')
            if newest:
                stats['newest_document'] = newest.get('crawled_at')
            
            return stats
            
        except Exception as e:
            logger.error(f"Ошибка получения статистики: {e}")
            return {}
    
    def cleanup_old_documents(self, days_old: int = 30) -> int:
        """Удалить старые документы"""
        try:
            cutoff_time = datetime.now() - timedelta(days=days_old)
            
            result = self.collection.delete_many({
                'crawled_at': {'$lt': cutoff_time},
                'status': {'$ne': 'important'}  # Не удаляем важные документы
            })
            
            logger.info(f"Удалено {result.deleted_count} старых документов")
            return result.deleted_count
            
        except Exception as e:
            logger.error(f"Ошибка очистки старых документов: {e}")
            return 0
    
    def close(self):
        """Закрыть соединение с MongoDB"""
        if self.client:
            self.client.close()
            logger.info("Соединение с MongoDB закрыто")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def save_document(self, document: Dict) -> bool:
        """Сохранение документа (новая версия)"""
        try:
            result = self.collection.insert_one(document)
            logger.debug(f"Документ сохранен: {result.inserted_id}")
            return True
        except Exception as e:
            logger.error(f"Ошибка сохранения документа: {e}")
            return False
    
    def update_document(self, url: str, html: str, update_data: Dict) -> bool:
        """Обновление документа"""
        try:
            # Дополняем update_data
            update_data['html'] = html
            update_data['last_checked'] = time.time()
            
            result = self.collection.update_one(
                {'url': url},
                {'$set': update_data}
            )
            
            return result.modified_count > 0
            
        except Exception as e:
            logger.error(f"Ошибка обновления документа {url}: {e}")
            return False
    
    def get_document_by_url(self, url: str) -> Optional[Dict]:
        """Получение документа по URL"""
        try:
            return self.collection.find_one({'url': url})
        except Exception as e:
            logger.error(f"Ошибка получения документа {url}: {e}")
            return None