#!/usr/bin/env python3
"""
Скрипт для построения индекса из документов в MongoDB
"""

import os
import sys
import json
import time
from datetime import datetime
from pymongo import MongoClient

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from src.python.cpp_bridge import CPPBridge

def build_index_from_mongodb(output_dir="data/index", limit=None):
    """
    Построение индекса из документов в MongoDB
    
    Args:
        output_dir: Директория для сохранения индекса
        limit: Ограничение количества документов
    """
    
    print("\n" + "="*70)
    print("ПОСТРОЕНИЕ БУЛЕВА ИНДЕКСА (ЛР4)")
    print("="*70)
    
    # Создаем директории
    os.makedirs(output_dir, exist_ok=True)
    
    # Подключаемся к MongoDB
    try:
        client = MongoClient('localhost', 27017, serverSelectionTimeoutMS=5000)
        client.admin.command('ping')
        
        db = client['search_engine_db']
        collection = db['documents']
        
        print("✓ Подключение к MongoDB успешно")
        
        # Получаем документы
        query = {
            'parsed': True,
            'text': {'$exists': True, '$ne': ''},
            'title': {'$exists': True, '$ne': ''}
        }
        
        if limit:
            cursor = collection.find(query).limit(limit)
        else:
            cursor = collection.find(query)
        
        documents = list(cursor)
        
        if not documents:
            print("❌ Нет документов для индексации")
            return False
        
        print(f"📄 Найдено документов: {len(documents)}")
        
    except Exception as e:
        print(f"❌ Ошибка подключения к MongoDB: {e}")
        return False
    
    # Инициализируем C++ движок
    print("\n🔧 Инициализация C++ индексатора...")
    
    # Создаем индекс через C++ интерфейс
    try:
        import ctypes
        import subprocess
        
        # Сначала собираем C++ библиотеку если нужно
        if not os.path.exists('src/cpp/build/libsearch_engine_full.so'):
            print("  Сборка C++ библиотеки...")
            result = subprocess.run(['./build_cpp.sh'], capture_output=True, text=True)
            if result.returncode != 0:
                print(f"  ❌ Ошибка сборки: {result.stderr}")
                return False
        
        # Загружаем библиотеку
        lib = ctypes.CDLL('src/cpp/build/libsearch_engine_full.so')
        
        # Настраиваем функции
        lib.create_indexer.restype = ctypes.c_void_p
        lib.create_indexer.argtypes = []
        
        lib.destroy_indexer.argtypes = [ctypes.c_void_p]
        
        lib.indexer_add_document.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.POINTER(ctypes.c_char_p),
            ctypes.c_size_t
        ]
        
        lib.indexer_build_index.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p
        ]
        lib.indexer_build_index.restype = ctypes.c_bool
        
        lib.indexer_get_stats.argtypes = [ctypes.c_void_p]
        lib.indexer_get_stats.restype = ctypes.c_void_p
        
        # Создаем индексатор
        indexer_ptr = lib.create_indexer()
        
        if not indexer_ptr:
            print("❌ Не удалось создать индексатор")
            return False
        
        print("✓ C++ индексатор инициализирован")
        
        # Токенизатор для извлечения терминов
        from lab3_simple import SimpleTokenizer
        tokenizer = SimpleTokenizer()
        
        # Индексируем документы
        print("\n📊 Индексация документов...")
        start_time = time.time()
        
        indexed_count = 0
        total_tokens = 0
        
        for i, doc in enumerate(documents):
            if i % 10 == 0:
                print(f"  Документ {i+1}/{len(documents)}")
            
            doc_id = i + 1
            url = doc.get('url', f'doc_{doc_id}')
            title = doc.get('title', 'Без заголовка')
            text = doc.get('text', '')
            
            # Токенизация
            tokens = tokenizer.tokenize(text)
            
            if not tokens:
                continue
            
            # Добавляем в индекс
            tokens_array = (ctypes.c_char_p * len(tokens))()
            for j, token in enumerate(tokens):
                tokens_array[j] = ctypes.c_char_p(token.encode('utf-8'))
            
            success = lib.indexer_add_document(
                indexer_ptr,
                ctypes.c_uint32(doc_id),
                ctypes.c_char_p(url.encode('utf-8')),
                ctypes.c_char_p(title.encode('utf-8')),
                tokens_array,
                ctypes.c_size_t(len(tokens))
            )
            
            if success:
                indexed_count += 1
                total_tokens += len(tokens)
        
        indexing_time = time.time() - start_time
        
        print(f"\n✅ Проиндексировано документов: {indexed_count}")
        print(f"📊 Всего токенов: {total_tokens:,}")
        print(f"⏱️  Время индексации: {indexing_time:.2f} сек")
        
        if indexing_time > 0:
            print(f"⚡ Скорость: {total_tokens/indexing_time:.0f} токенов/сек")
        
        # Строим и сохраняем индекс
        print("\n💾 Сохранение индекса...")
        output_path = os.path.join(output_dir, 'main_index')
        output_bytes = output_path.encode('utf-8')
        
        success = lib.indexer_build_index(indexer_ptr, output_bytes)
        
        if not success:
            print("❌ Ошибка сохранения индекса")
            lib.destroy_indexer(indexer_ptr)
            return False
        
        print(f"✓ Индекс сохранен в: {output_path}")
        
        # Получаем статистику
        stats_ptr = lib.indexer_get_stats(indexer_ptr)
        
        # Очистка
        lib.destroy_indexer(indexer_ptr)
        
        # Сохраняем метаданные
        metadata = {
            'index_version': '1.0',
            'index_date': datetime.now().isoformat(),
            'documents_indexed': indexed_count,
            'total_tokens': total_tokens,
            'indexing_time': indexing_time,
            'index_dir': output_dir,
            'source': 'MongoDB',
            'database': 'search_engine_db'
        }
        
        with open(os.path.join(output_dir, 'metadata.json'), 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        
        print("\n📁 СОХРАНЕННЫЕ ФАЙЛЫ:")
        print(f"  • {output_dir}/main_index (бинарный индекс)")
        print(f"  • {output_dir}/metadata.json (метаданные)")
        
        return True
        
    except Exception as e:
        print(f"❌ Ошибка при построении индекса: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Основная функция"""
    
    # Парсим аргументы
    import argparse
    parser = argparse.ArgumentParser(description='Построение поискового индекса')
    parser.add_argument('--output', '-o', default='data/index', 
                       help='Директория для сохранения индекса')
    parser.add_argument('--limit', '-l', type=int, 
                       help='Ограничение количества документов')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Подробный вывод')
    
    args = parser.parse_args()
    
    # Построение индекса
    success = build_index_from_mongodb(args.output, args.limit)
    
    if success:
        print("\n" + "="*70)
        print("✅ ИНДЕКС УСПЕШНО ПОСТРОЕН!")
        print("="*70)
        
        # Показываем статистику
        try:
            with open(os.path.join(args.output, 'metadata.json'), 'r') as f:
                metadata = json.load(f)
            
            print(f"\n📊 СТАТИСТИКА ИНДЕКСА:")
            print(f"   Документов: {metadata['documents_indexed']}")
            print(f"   Токенов: {metadata['total_tokens']:,}")
            print(f"   Время: {metadata['indexing_time']:.2f} сек")
            print(f"   Дата: {metadata['index_date']}")
            print(f"   Директория: {metadata['index_dir']}")
            
        except:
            pass
    else:
        print("\n❌ ОШИБКА ПРИ ПОСТРОЕНИИ ИНДЕКСА")
        sys.exit(1)

if __name__ == '__main__':
    main()