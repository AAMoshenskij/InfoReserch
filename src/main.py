#!/usr/bin/env python3
"""
Главный файл поискового робота для ЛР2
"""

import sys
import os

# Добавляем корневую директорию в путь Python
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yaml
import logging
import argparse
from pathlib import Path
import time

# Импорты модулей
try:
    from src.utils.config_loader import ConfigLoader, get_config_loader
    from src.database.mongodb_handler import MongoDBHandler
    from src.crawler.rg62_crawler import RG62Crawler
    from src.crawler.kp_crawler import KPCrawler
    from src.utils.robots_checker import RobotsChecker
except ImportError as e:
    print(f"Ошибка импорта: {e}")
    print("Проверьте, что все модули установлены и импорты корректны")
    sys.exit(1)

def setup_logging(config, log_file='logs/crawler.log'):
    """Настройка логирования"""
    # Создаем директорию для логов
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    
    # Базовая конфигурация
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_file, encoding='utf-8')
        ]
    )
    
    return logging.getLogger(__name__)

def parse_arguments():
    """Парсинг аргументов командной строки"""
    parser = argparse.ArgumentParser(description='Поисковый робот для ЛР2')
    parser.add_argument('config', help='Путь к YAML конфигурационному файлу')
    parser.add_argument('--site', help='Запустить только указанный сайт')
    parser.add_argument('--max-pages', type=int, help='Максимальное количество страниц для скачивания')
    parser.add_argument('--test', action='store_true', help='Тестовый режим')
    parser.add_argument('--stats', action='store_true', help='Показать статистику и выйти')
    
    return parser.parse_args()

def load_config(config_path):
    """Загрузка конфигурации"""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        print(f"Файл конфигурации не найден: {config_path}")
        sys.exit(1)
    except yaml.YAMLError as e:
        print(f"Ошибка в YAML файле {config_path}: {e}")
        sys.exit(1)

def main():
    """Основная функция"""
    args = parse_arguments()
    
    # Сначала настраиваем минимальное логирование для ошибок загрузки
    logger = logging.getLogger(__name__)
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    
    try:
        # Загружаем конфигурацию
        logger.info(f"Загрузка конфигурации из {args.config}")
        config = load_config(args.config)
        
        # Теперь настраиваем полное логирование
        log_config = config.get('logging', {})
        log_file = log_config.get('log_file', 'logs/crawler.log')
        logger = setup_logging(config, log_file)
        
        logger.info("=" * 60)
        logger.info("ЗАПУСК ПОИСКОВОГО РОБОТА")
        logger.info("=" * 60)
        
        # Подключаемся к MongoDB
        logger.info("Подключение к MongoDB...")
        try:
            db_handler = MongoDBHandler(config['mongodb'])
        except Exception as e:
            logger.error(f"Ошибка подключения к MongoDB: {e}")
            logger.info("Убедитесь, что MongoDB запущен: sudo systemctl start mongod")
            sys.exit(1)
        
        # Если запрошена статистика
        if args.stats:
            stats = db_handler.get_statistics()
            logger.info(f"Статистика БД: {stats}")
            db_handler.close()
            return
        
        # Получаем список сайтов для обхода
        robot_config = config.get('robot', {})
        sites_config = robot_config.get('sites', {})
        
        if args.site:
            # Только указанный сайт
            if args.site in sites_config:
                sites_to_crawl = {args.site: sites_config[args.site]}
            else:
                logger.error(f"Сайт {args.site} не найден в конфигурации")
                db_handler.close()
                return
        else:
            # Все включенные сайты
            sites_to_crawl = {}
            for site_name, site_config in sites_config.items():
                if site_config.get('enabled', True):
                    # Объединяем общие настройки с настройками сайта
                    site_full_config = robot_config.copy()
                    site_full_config.update(site_config)
                    sites_to_crawl[site_name] = site_full_config
        
        if not sites_to_crawl:
            logger.warning("Нет включенных сайтов для обхода")
            db_handler.close()
            return
        
        # Создаем проверяльщик robots.txt
        user_agent = robot_config.get('user_agent', 'SearchBot/1.0')
        robots_checker = RobotsChecker(user_agent)
        
        # Запускаем краулеры для каждого сайта
        all_stats = {}
        
        for site_name, site_config in sites_to_crawl.items():
            logger.info(f"\n{'='*60}")
            logger.info(f"ЗАПУСК КРАУЛЕРА ДЛЯ: {site_name}")
            logger.info(f"{'='*60}")
            
            # Переопределяем максимальное количество страниц если задано в аргументах
            if args.max_pages:
                site_config['max_pages'] = args.max_pages
            
            # Выбираем нужный краулер
            crawler = None
            try:
                if site_name == 'rg62':
                    crawler = RG62Crawler(site_config, db_handler, robots_checker)
                elif site_name == 'kp':
                    crawler = KPCrawler(site_config, db_handler, robots_checker)
                else:
                    logger.warning(f"Неизвестный сайт: {site_name}")
                    continue
            except Exception as e:
                logger.error(f"Ошибка создания краулера {site_name}: {e}")
                continue
            
            if crawler is None:
                logger.error(f"Не удалось создать краулер для {site_name}")
                continue
            
            # Тестовый режим
            if args.test:
                logger.info(f"ТЕСТОВЫЙ РЕЖИМ для {site_name}")
                # Простой тест подключения
                test_url = site_config.get('base_url', '')
                if test_url:
                    logger.info(f"Тестируем подключение к {test_url}")
                    try:
                        import requests
                        response = requests.get(test_url, timeout=10)
                        logger.info(f"Статус: {response.status_code}")
                    except Exception as e:
                        logger.error(f"Ошибка теста: {e}")
                continue
            
            # Запускаем краулер
            start_time = time.time()
            try:
                stats = crawler.run()
            except Exception as e:
                logger.error(f"Ошибка запуска краулера {site_name}: {e}")
                continue
            
            elapsed_time = time.time() - start_time
            
            # Сохраняем статистику
            stats['elapsed_time'] = elapsed_time
            all_stats[site_name] = stats
            
            # Пауза между сайтами
            if len(sites_to_crawl) > 1:
                logger.info(f"Пауза 5 секунд перед следующим сайтом...")
                time.sleep(5)
        
        # Выводим итоговую статистику
        logger.info("\n" + "=" * 60)
        logger.info("ИТОГОВАЯ СТАТИСТИКА")
        logger.info("=" * 60)
        
        total_downloaded = 0
        total_time = 0
        
        for site_name, stats in all_stats.items():
            logger.info(f"\n{site_name}:")
            logger.info(f"  Скачано: {stats.get('total_downloaded', 0)}")
            logger.info(f"  Ошибок: {stats.get('total_failed', 0)}")
            logger.info(f"  Время: {stats.get('elapsed_time', 0):.1f} сек")
            
            total_downloaded += stats.get('total_downloaded', 0)
            total_time += stats.get('elapsed_time', 0)
        
        logger.info(f"\nИтого:")
        logger.info(f"  Всего скачано: {total_downloaded} документов")
        logger.info(f"  Общее время: {total_time:.1f} секунд")
        if total_time > 0:
            logger.info(f"  Скорость: {total_downloaded / total_time * 3600:.1f} док/час")
        
        # Статистика БД
        try:
            db_stats = db_handler.get_statistics()
            logger.info(f"\nБаза данных:")
            logger.info(f"  Всего документов: {db_stats.get('total_documents', 0)}")
        except:
            pass
        
        # Закрываем соединение с БД
        db_handler.close()
        
        logger.info("\nРобот завершил работу успешно!")
        
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}", exc_info=True)
        sys.exit(1)

if __name__ == '__main__':
    main()