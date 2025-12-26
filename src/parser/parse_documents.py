#!/usr/bin/env python3
"""
Парсинг скачанных HTML документов и сохранение чистого текста
"""

import sys
import os

# Получаем абсолютный путь к директории скрипта
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(os.path.dirname(SCRIPT_DIR))

# Добавляем необходимые пути в sys.path
sys.path.insert(0, SCRIPT_DIR)
sys.path.insert(0, PROJECT_ROOT)

from pymongo import MongoClient
import time
import json
import logging

# Функция для импорта модуля по пути
def import_module_from_file(filepath):
    import importlib.util
    module_name = os.path.splitext(os.path.basename(filepath))[0]
    spec = importlib.util.spec_from_file_location(module_name, filepath)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# Импортируем ваши парсеры
try:
    # Пробуем стандартный импорт
    from rg62_parser import RG62Parser
    from kp_parser import KPParser
except ImportError:
    try:
        # Пробуем импорт через importlib
        rg62_module = import_module_from_file(os.path.join(SCRIPT_DIR, 'rg62_parser.py'))
        kp_module = import_module_from_file(os.path.join(SCRIPT_DIR, 'kp_parser.py'))
        RG62Parser = rg62_module.RG62Parser
        KPParser = kp_module.KPParser
    except Exception as e:
        print(f"Ошибка импорта парсеров: {e}")
        print(f"Директория скрипта: {SCRIPT_DIR}")
        print("Содержимое директории:")
        for item in os.listdir(SCRIPT_DIR):
            print(f"  {item}")
        sys.exit(1)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def parse_all_documents():
    """Парсинг всех документов из MongoDB"""
    # Подключение к MongoDB
    client = MongoClient('localhost', 27017)
    db = client['search_engine_db']
    collection = db['documents']
    
    # Получаем только необработанные документы
    query = {'parsed': {'$ne': True}}
    total_to_parse = collection.count_documents(query)
    
    if total_to_parse == 0:
        # Проверяем все документы
        total = collection.count_documents({})
        parsed = collection.count_documents({'parsed': True})
        print(f"Всего документов: {total}")
        print(f"Уже спаршено: {parsed}")
        
        if total == parsed:
            print("Все документы уже обработаны!")
            return {'already_parsed': True}
        else:
            # Обрабатываем все
            query = {}
            total_to_parse = total - parsed
    
    print(f"Документов для обработки: {total_to_parse}")
    
    parsed_count = 0
    failed_count = 0
    start_time = time.time()
    
    # Обрабатываем документы
    for doc in collection.find(query):
        try:
            doc_id = doc['_id']
            url = doc['url']
            html = doc.get('html', '')
            source = doc.get('source', '')
            
            if not html:
                logger.warning(f"Пустой HTML для {url}")
                failed_count += 1
                continue
            
            # Выбираем парсер по источнику
            if 'rg62' in source.lower() or 'rg62' in url:
                parser = RG62Parser(html_content=html)
                parser_type = 'RG62'
            elif 'kp' in source.lower() or 'kp.ru' in url:
                parser = KPParser(html_content=html)
                parser_type = 'KP'
            else:
                # По умолчанию RG62
                parser = RG62Parser(html_content=html)
                parser_type = 'default'
            
            # Извлекаем данные
            metadata = parser.extract_metadata()
            clean_text = parser.get_clean_text(min_paragraph_length=50)
            
            # Обновляем документ в БД
            update_data = {
                'parsed': True,
                'parser_used': parser_type,
                'title': metadata.get('title', ''),
                'text': clean_text,
                'author': metadata.get('author', ''),
                'date': metadata.get('date', ''),
                'description': metadata.get('description', ''),
                'keywords': metadata.get('keywords', []),
                'word_count': metadata.get('word_count', 0),
                'char_count': metadata.get('char_count', 0),
                'parsed_at': time.time(),
                'text_length': len(clean_text)
            }
            
            collection.update_one(
                {'_id': doc_id},
                {'$set': update_data}
            )
            
            parsed_count += 1
            
            # Прогресс
            if parsed_count % 5 == 0:
                elapsed = time.time() - start_time
                rate = parsed_count / elapsed if elapsed > 0 else 0
                remaining = total_to_parse - parsed_count
                eta = remaining / rate if rate > 0 else 0
                
                logger.info(f"Обработано: {parsed_count}/{total_to_parse} "
                          f"({parsed_count/total_to_parse*100:.1f}%) "
                          f"Скорость: {rate:.1f} док/сек, "
                          f"Осталось: ~{eta:.0f} сек")
            
        except Exception as e:
            logger.error(f"Ошибка парсинга {doc.get('url', 'N/A')}: {e}")
            failed_count += 1
    
    # Статистика
    elapsed_time = time.time() - start_time
    total_docs = collection.count_documents({})
    parsed_docs = collection.count_documents({'parsed': True})
    
    stats = {
        'total_documents': total_docs,
        'parsed_documents': parsed_docs,
        'parsed_now': parsed_count,
        'failed_now': failed_count,
        'elapsed_time': elapsed_time,
        'parsing_rate': parsed_count / elapsed_time if elapsed_time > 0 else 0,
        'completion_percentage': (parsed_docs / total_docs * 100) if total_docs > 0 else 0
    }
    
    print("\n" + "="*60)
    print("РЕЗУЛЬТАТЫ ПАРСИНГА")
    print("="*60)
    print(f"Всего документов в БД: {stats['total_documents']}")
    print(f"Спаршено документов: {stats['parsed_documents']}")
    print(f"Обработано сейчас: {stats['parsed_now']}")
    print(f"Ошибок: {stats['failed_now']}")
    print(f"Затраченное время: {stats['elapsed_time']:.1f} сек")
    print(f"Скорость: {stats['parsing_rate']:.1f} док/сек")
    print(f"Завершено: {stats['completion_percentage']:.1f}%")
    
    # Сохраняем статистику
    with open('data/parsing_stats.json', 'w', encoding='utf-8') as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    
    # Пример спаршенного текста
    if parsed_docs > 0:
        sample = collection.find_one({'parsed': True, 'text': {'$exists': True}})
        if sample:
            print(f"\nПример спаршенного текста ({sample.get('source', 'N/A')}):")
            print(f"URL: {sample['url']}")
            print(f"Заголовок: {sample.get('title', 'N/A')}")
            print(f"Длина текста: {len(sample.get('text', ''))} символов")
            print(f"Текст (первые 300 символов):")
            print(sample.get('text', '')[:300] + "...")
    
    return stats

if __name__ == '__main__':
    parse_all_documents()