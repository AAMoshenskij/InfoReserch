#!/usr/bin/env python3
"""
Загрузчик конфигурации из YAML файлов
"""

import yaml
import os
import logging
from typing import Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class ConfigLoader:
    """Класс для загрузки и управления конфигурацией"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Инициализация загрузчика конфигурации
        
        Args:
            config_path: Путь к файлу конфигурации
        """
        self.config_path = config_path
        self.config: Dict[str, Any] = {}
        
        if config_path:
            self.load(config_path)
    
    def load(self, config_path: str) -> Dict[str, Any]:
        """
        Загрузка конфигурации из YAML файла
        
        Args:
            config_path: Путь к файлу конфигурации
        
        Returns:
            Загруженная конфигурация
        
        Raises:
            FileNotFoundError: Если файл не существует
            yaml.YAMLError: Если файл содержит некорректный YAML
        """
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"Конфигурационный файл не найден: {config_path}")
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                self.config = yaml.safe_load(f)
            
            self.config_path = config_path
            logger.info(f"Конфигурация загружена из {config_path}")
            
            # Валидация конфигурации
            self._validate_config()
            
            return self.config
            
        except yaml.YAMLError as e:
            logger.error(f"Ошибка парсинга YAML в файле {config_path}: {e}")
            raise
        except Exception as e:
            logger.error(f"Ошибка загрузки конфигурации из {config_path}: {e}")
            raise
    
    def _validate_config(self):
        """Валидация загруженной конфигурации"""
        required_sections = ['mongodb', 'robot', 'logging']
        
        for section in required_sections:
            if section not in self.config:
                raise ValueError(f"Отсутствует обязательная секция в конфиге: {section}")
        
        # Проверка MongoDB
        mongodb_required = ['host', 'port', 'database', 'collection']
        for field in mongodb_required:
            if field not in self.config['mongodb']:
                raise ValueError(f"Отсутствует поле {field} в секции mongodb")
        
        # Проверка робота
        if 'sites' not in self.config['robot']:
            raise ValueError("Отсутствует секция sites в robot")
        
        # Проверка сайтов
        for site_name, site_config in self.config['robot']['sites'].items():
            if not isinstance(site_config, dict):
                raise ValueError(f"Конфигурация сайта {site_name} должна быть словарем")
            
            if 'base_url' not in site_config:
                raise ValueError(f"Отсутствует base_url для сайта {site_name}")
        
        logger.info("Конфигурация успешно валидирована")
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Получение значения из конфигурации по ключу
        
        Args:
            key: Ключ в формате dot notation (например, 'mongodb.host')
            default: Значение по умолчанию, если ключ не найден
        
        Returns:
            Значение из конфигурации
        """
        keys = key.split('.')
        value = self.config
        
        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key: str, value: Any):
        """
        Установка значения в конфигурации
        
        Args:
            key: Ключ в формате dot notation
            value: Значение для установки
        """
        keys = key.split('.')
        config = self.config
        
        # Проходим по всем ключам кроме последнего
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        # Устанавливаем значение
        config[keys[-1]] = value
        logger.debug(f"Установлено значение {key} = {value}")
    
    def save(self, config_path: Optional[str] = None):
        """
        Сохранение конфигурации в файл
        
        Args:
            config_path: Путь для сохранения (если None, используется текущий)
        """
        save_path = config_path or self.config_path
        if not save_path:
            raise ValueError("Не указан путь для сохранения конфигурации")
        
        try:
            # Создаем директорию если нужно
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            
            with open(save_path, 'w', encoding='utf-8') as f:
                yaml.dump(self.config, f, default_flow_style=False, allow_unicode=True, indent=2)
            
            logger.info(f"Конфигурация сохранена в {save_path}")
            
        except Exception as e:
            logger.error(f"Ошибка сохранения конфигурации в {save_path}: {e}")
            raise
    
    def get_site_config(self, site_name: str) -> Dict[str, Any]:
        """
        Получение конфигурации для конкретного сайта
        
        Args:
            site_name: Имя сайта
        
        Returns:
            Конфигурация сайта
        
        Raises:
            ValueError: Если сайт не найден в конфигурации
        """
        sites = self.get('robot.sites', {})
        
        if site_name not in sites:
            raise ValueError(f"Сайт {site_name} не найден в конфигурации")
        
        site_config = sites[site_name].copy()
        
        # Добавляем общие настройки робота
        robot_config = self.get('robot', {}).copy()
        # Удаляем секцию sites, чтобы не дублировать
        if 'sites' in robot_config:
            del robot_config['sites']
        
        # Объединяем конфигурации (настройки сайта имеют приоритет)
        return {**robot_config, **site_config}
    
    def get_enabled_sites(self) -> Dict[str, Dict[str, Any]]:
        """
        Получение списка включенных сайтов
        
        Returns:
            Словарь с конфигурациями включенных сайтов
        """
        sites = self.get('robot.sites', {})
        enabled_sites = {}
        
        for site_name, site_config in sites.items():
            if site_config.get('enabled', True):
                enabled_sites[site_name] = self.get_site_config(site_name)
        
        return enabled_sites
    
    def reload(self) -> Dict[str, Any]:
        """Перезагрузка конфигурации из файла"""
        if not self.config_path:
            raise ValueError("Не указан путь к конфигурационному файлу")
        
        logger.info(f"Перезагрузка конфигурации из {self.config_path}")
        return self.load(self.config_path)
    
    def update_from_dict(self, config_dict: Dict[str, Any]):
        """
        Обновление конфигурации из словаря
        
        Args:
            config_dict: Словарь с новыми значениями
        """
        # Рекурсивное обновление словаря
        def deep_update(source, update):
            for key, value in update.items():
                if isinstance(value, dict) and key in source and isinstance(source[key], dict):
                    deep_update(source[key], value)
                else:
                    source[key] = value
        
        deep_update(self.config, config_dict)
        logger.info("Конфигурация обновлена из словаря")
    
    def create_default_config(self) -> Dict[str, Any]:
        """Создание конфигурации по умолчанию"""
        default_config = {
            'version': '1.0',
            'mongodb': {
                'host': 'localhost',
                'port': 27017,
                'database': 'search_engine',
                'collection': 'documents'
            },
            'robot': {
                'max_pages_total': 1000,
                'request_timeout': 15,
                'user_agent': 'SearchBot/1.0',
                'respect_robots': True,
                'resume_enabled': True,
                'max_threads': 4,
                'queue_size': 1000,
                'sites': {
                    'rg62': {
                        'enabled': True,
                        'base_url': 'https://rg62.info',
                        'start_urls': ['https://rg62.info/novosti/'],
                        'max_pages': 500,
                        'delay': 2.0
                    },
                    'kp': {
                        'enabled': True,
                        'base_url': 'https://www.tula.kp.ru',
                        'start_urls': ['https://www.tula.kp.ru/'],
                        'max_pages': 500,
                        'delay': 3.0
                    }
                }
            },
            'logging': {
                'level': 'INFO',
                'log_file': 'logs/crawler.log',
                'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            }
        }
        
        self.config = default_config
        return default_config
    
    def print_summary(self):
        """Вывод сводки конфигурации"""
        if not self.config:
            logger.warning("Конфигурация не загружена")
            return
        
        print("\n" + "="*60)
        print("СВОДКА КОНФИГУРАЦИИ")
        print("="*60)
        
        # MongoDB
        print("\nMongoDB:")
        mongodb = self.get('mongodb', {})
        print(f"  Хост: {mongodb.get('host', 'N/A')}:{mongodb.get('port', 'N/A')}")
        print(f"  База данных: {mongodb.get('database', 'N/A')}")
        print(f"  Коллекция: {mongodb.get('collection', 'N/A')}")
        
        # Робот
        print("\nРобот:")
        robot = self.get('robot', {})
        print(f"  Максимум страниц: {robot.get('max_pages_total', 'N/A')}")
        print(f"  User-Agent: {robot.get('user_agent', 'N/A')}")
        print(f"  Потоков: {robot.get('max_threads', 'N/A')}")
        print(f"  Возобновление: {'Включено' if robot.get('resume_enabled') else 'Выключено'}")
        
        # Сайты
        print("\nСайты:")
        sites = self.get_enabled_sites()
        for site_name, site_config in sites.items():
            print(f"  {site_name}:")
            print(f"    URL: {site_config.get('base_url', 'N/A')}")
            print(f"    Максимум страниц: {site_config.get('max_pages', 'N/A')}")
            print(f"    Задержка: {site_config.get('delay', 'N/A')} сек")
        
        print("\n" + "="*60)

# Глобальный экземпляр для удобства
_config_loader: Optional[ConfigLoader] = None

def get_config_loader(config_path: Optional[str] = None) -> ConfigLoader:
    """
    Получение глобального экземпляра загрузчика конфигурации
    
    Args:
        config_path: Путь к файлу конфигурации (только при первом вызове)
    
    Returns:
        Экземпляр ConfigLoader
    """
    global _config_loader
    
    if _config_loader is None and config_path:
        _config_loader = ConfigLoader(config_path)
    elif _config_loader is None:
        raise ValueError("ConfigLoader не инициализирован. Укажите config_path при первом вызове.")
    
    return _config_loader