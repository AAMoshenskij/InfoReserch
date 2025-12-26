#!/usr/bin/env python3
"""
CLI интерфейс для поиска по индексу (ЛР5)
"""

import os
import sys
import time
import json
import argparse
from datetime import datetime

class SearchCLI:
    """Командный интерфейс для поиска"""
    
    def __init__(self, index_dir='data/index'):
        self.index_dir = index_dir
        self.searcher = None
        
    def load_index(self):
        """Загрузка индекса"""
        try:
            import ctypes
            
            # Загружаем библиотеку
            lib_path = 'build/libsearch_engine_full.so'
            if not os.path.exists(lib_path):
                print(f"❌ Библиотека не найдена: {lib_path}")
                return False
            
            lib = ctypes.CDLL(lib_path)
            
            # Настраиваем функции
            lib.create_searcher.restype = ctypes.c_void_p
            lib.create_searcher.argtypes = []
            
            lib.destroy_searcher.argtypes = [ctypes.c_void_p]
            
            lib.searcher_load_index.argtypes = [
                ctypes.c_void_p,
                ctypes.c_char_p
            ]
            lib.searcher_load_index.restype = ctypes.c_bool
            
            lib.searcher_search.argtypes = [
                ctypes.c_void_p,
                ctypes.c_char_p,
                ctypes.c_size_t,
                ctypes.c_size_t,
                ctypes.POINTER(ctypes.c_uint32),
                ctypes.POINTER(ctypes.c_char_p),
                ctypes.POINTER(ctypes.c_char_p),
                ctypes.POINTER(ctypes.c_double)
            ]
            lib.searcher_search.restype = ctypes.c_size_t
            
            # Создаем поисковик
            self.searcher_ptr = lib.create_searcher()
            
            if not self.searcher_ptr:
                print("❌ Не удалось создать поисковик")
                return False
            
            # Загружаем индекс
            index_path = os.path.join(self.index_dir, 'main_index')
            if not os.path.exists(index_path):
                print(f"❌ Индекс не найден: {index_path}")
                return False
            
            success = lib.searcher_load_index(
                self.searcher_ptr,
                ctypes.c_char_p(index_path.encode('utf-8'))
            )
            
            if not success:
                print("❌ Ошибка загрузки индекса")
                lib.destroy_searcher(self.searcher_ptr)
                return False
            
            self.lib = lib
            print("✓ Индекс загружен")
            return True
            
        except Exception as e:
            print(f"❌ Ошибка загрузки индекса: {e}")
            return False
    
    def search(self, query, limit=10, offset=0):
        """Выполнение поискового запроса"""
        if not self.searcher_ptr:
            print("❌ Индекс не загружен")
            return []
        
        try:
            # Подготавливаем массивы для результатов
            doc_ids = (ctypes.c_uint32 * limit)()
            urls = (ctypes.c_char_p * limit)()
            titles = (ctypes.c_char_p * limit)()
            scores = (ctypes.c_double * limit)()
            
            # Выполняем поиск
            start_time = time.time()
            
            result_count = self.lib.searcher_search(
                self.searcher_ptr,
                ctypes.c_char_p(query.encode('utf-8')),
                ctypes.c_size_t(limit),
                ctypes.c_size_t(offset),
                doc_ids,
                urls,
                titles,
                scores
            )
            
            query_time = time.time() - start_time
            
            # Формируем результаты
            results = []
            for i in range(result_count):
                result = {
                    'doc_id': doc_ids[i],
                    'url': ctypes.string_at(urls[i]).decode('utf-8'),
                    'title': ctypes.string_at(titles[i]).decode('utf-8'),
                    'score': scores[i]
                }
                results.append(result)
            
            return results, query_time
            
        except Exception as e:
            print(f"❌ Ошибка поиска: {e}")
            return [], 0
    
    def interactive_mode(self):
        """Интерактивный режим"""
        print("\n" + "="*70)
        print("🔍 ИНТЕРАКТИВНЫЙ ПОИСК")
        print("="*70)
        print("Поддерживаемые операторы:")
        print("  • Пробел или && - И")
        print("  • || - ИЛИ")
        print("  • ! - НЕ")
        print("  • () - скобки для группировки")
        print("Примеры: (красный || желтый) автомобиль !джип")
        print("Для выхода введите: exit, quit или :q")
        print("="*70)
        
        while True:
            try:
                query = input("\nПоисковый запрос: ").strip()
                
                if query.lower() in ['exit', 'quit', ':q']:
                    break
                
                if not query:
                    continue
                
                # Выполняем поиск
                results, query_time = self.search(query, limit=10)
                
                print(f"\nНайдено результатов: {len(results)}")
                print(f"Время выполнения: {query_time:.3f} сек")
                
                if results:
                    print("\nРезультаты:")
                    for i, result in enumerate(results, 1):
                        print(f"\n{i}. {result['title']}")
                        print(f"   URL: {result['url']}")
                        print(f"   ID: {result['doc_id']}, Score: {result['score']:.3f}")
                else:
                    print("По вашему запросу ничего не найдено.")
                
            except KeyboardInterrupt:
                print("\n\nЗавершение работы...")
                break
            except Exception as e:
                print(f"Ошибка: {e}")
    
    def batch_mode(self, input_file, output_file):
        """Пакетный режим обработки файла"""
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                queries = [line.strip() for line in f if line.strip()]
            
            print(f"Загружено запросов: {len(queries)}")
            
            results = []
            total_time = 0
            
            for i, query in enumerate(queries, 1):
                print(f"Обработка запроса {i}/{len(queries)}: {query}")
                
                query_results, query_time = self.search(query, limit=50)
                total_time += query_time
                
                results.append({
                    'query': query,
                    'time': query_time,
                    'results_count': len(query_results),
                    'results': query_results[:10]  # Сохраняем только топ-10
                })
            
            # Сохраняем результаты
            output_data = {
                'timestamp': datetime.now().isoformat(),
                'total_queries': len(queries),
                'total_time': total_time,
                'avg_time': total_time / len(queries) if queries else 0,
                'results': results
            }
            
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(output_data, f, ensure_ascii=False, indent=2)
            
            print(f"\n✅ Результаты сохранены в: {output_file}")
            print(f"📊 Статистика:")
            print(f"   Запросов: {len(queries)}")
            print(f"   Общее время: {total_time:.2f} сек")
            print(f"   Среднее время: {total_time/len(queries):.3f} сек/запрос" if queries else "")
            
        except Exception as e:
            print(f"❌ Ошибка в пакетном режиме: {e}")
    
    def close(self):
        """Освобождение ресурсов"""
        if hasattr(self, 'searcher_ptr') and self.searcher_ptr:
            self.lib.destroy_searcher(self.searcher_ptr)

def main():
    """Основная функция CLI"""
    parser = argparse.ArgumentParser(
        description='Поиск по индексу - CLI интерфейс',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  %(prog)s                      # Интерактивный режим
  %(prog)s -q "машинное обучение"    # Один запрос
  %(prog)s -i queries.txt -o results.json  # Пакетный режим
  %(prog)s --test               # Тестовый режим
        """
    )
    
    parser.add_argument('-q', '--query', help='Поисковый запрос')
    parser.add_argument('-i', '--input', help='Файл с запросами (по одному в строке)')
    parser.add_argument('-o', '--output', default='search_results.json',
                       help='Файл для сохранения результатов (по умолчанию: search_results.json)')
    parser.add_argument('--index', default='data/index',
                       help='Директория с индексом (по умолчанию: data/index)')
    parser.add_argument('--limit', type=int, default=10,
                       help='Количество результатов (по умолчанию: 10)')
    parser.add_argument('--test', action='store_true',
                       help='Тестовый режим с демонстрационными запросами')
    
    args = parser.parse_args()
    
    # Инициализация
    cli = SearchCLI(args.index)
    
    if not cli.load_index():
        sys.exit(1)
    
    try:
        # Тестовый режим
        if args.test:
            test_queries = [
                "машинное обучение",
                "нейронные сети И искусственный интеллект",
                "(красный || синий) автомобиль",
                "программирование !java",
                "python && (машинное обучение || анализ данных)"
            ]
            
            print("\n" + "="*70)
            print("🧪 ТЕСТОВЫЙ РЕЖИМ")
            print("="*70)
            
            for query in test_queries:
                print(f"\n📝 Запрос: {query}")
                results, query_time = cli.search(query, args.limit)
                
                print(f"   Найдено: {len(results)} результатов")
                print(f"   Время: {query_time:.3f} сек")
                
                if results:
                    print("   Топ-3 результата:")
                    for i, result in enumerate(results[:3], 1):
                        print(f"     {i}. {result['title'][:60]}...")
        
        # Один запрос
        elif args.query:
            print(f"\n🔍 Поиск: {args.query}")
            results, query_time = cli.search(args.query, args.limit)
            
            print(f"\nНайдено результатов: {len(results)}")
            print(f"Время выполнения: {query_time:.3f} сек")
            
            if results:
                print("\nРезультаты:")
                for i, result in enumerate(results, 1):
                    print(f"\n{i}. {result['title']}")
                    print(f"   URL: {result['url']}")
                    print(f"   ID: {result['doc_id']}, Score: {result['score']:.3f}")
            
            # Сохраняем в файл
            if args.output:
                output_data = {
                    'query': args.query,
                    'time': query_time,
                    'results_count': len(results),
                    'results': results,
                    'timestamp': datetime.now().isoformat()
                }
                
                with open(args.output, 'w', encoding='utf-8') as f:
                    json.dump(output_data, f, ensure_ascii=False, indent=2)
                
                print(f"\n✅ Результаты сохранены в: {args.output}")
        
        # Пакетный режим
        elif args.input:
            if not os.path.exists(args.input):
                print(f"❌ Файл не найден: {args.input}")
                sys.exit(1)
            
            cli.batch_mode(args.input, args.output)
        
        # Интерактивный режим
        else:
            cli.interactive_mode()
    
    finally:
        cli.close()

if __name__ == '__main__':
    main()