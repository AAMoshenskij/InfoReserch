#!/usr/bin/env python3
"""
Интерфейс для C++ поисковика
"""

import ctypes
import os
import sys
import time
from typing import List, Dict, Any

class CppSearcher:
    """Обертка для C++ поисковика"""
    
    def __init__(self, index_dir='data/index'):
        self.index_dir = index_dir
        self.lib = None
        self.searcher_ptr = None
        self.index_loaded = False
        self._load_library()
    
    def _load_library(self):
        """Загрузка C++ библиотеки"""
        try:
            # Путь к библиотеке
            lib_paths = [
                'build/libsearch_engine_full.so',
                'lib/libsearch_engine_full.so',
                '../build/libsearch_engine_full.so'
            ]
            
            lib_path = None
            for path in lib_paths:
                if os.path.exists(path):
                    lib_path = os.path.abspath(path)
                    break
            
            if not lib_path:
                raise FileNotFoundError("C++ библиотека не найдена")
            
            print(f"📦 Загрузка C++ библиотеки: {lib_path}")
            self.lib = ctypes.CDLL(lib_path)
            
            # Настраиваем функции
            self._setup_functions()
            
            # Создаем поисковик
            self.searcher_ptr = self.lib.create_searcher()
            if not self.searcher_ptr:
                raise RuntimeError("Не удалось создать поисковик")
            
            print("✅ C++ библиотека загружена")
            
        except Exception as e:
            print(f"❌ Ошибка загрузки C++ библиотеки: {e}")
            # В случае ошибки используем Python fallback
            from web_searcher import PythonSearcher
            self.fallback_searcher = PythonSearcher()
            self.use_fallback = True
            return
        
        self.use_fallback = False
    
    def _setup_functions(self):
        """Настройка функций C++ библиотеки"""
        # create_searcher
        self.lib.create_searcher.restype = ctypes.c_void_p
        self.lib.create_searcher.argtypes = []
        
        # destroy_searcher
        self.lib.destroy_searcher.argtypes = [ctypes.c_void_p]
        self.lib.destroy_searcher.restype = None
        
        # searcher_load_index
        self.lib.searcher_load_index.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p
        ]
        self.lib.searcher_load_index.restype = ctypes.c_bool
        
        # searcher_search
        self.lib.searcher_search.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_size_t,
            ctypes.c_size_t,
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.POINTER(ctypes.c_char_p),
            ctypes.POINTER(ctypes.c_char_p),
            ctypes.POINTER(ctypes.c_double)
        ]
        self.lib.searcher_search.restype = ctypes.c_size_t
        
        # searcher_free_results
        self.lib.searcher_free_results.argtypes = [
            ctypes.POINTER(ctypes.c_char_p),
            ctypes.POINTER(ctypes.c_char_p),
            ctypes.c_size_t
        ]
        self.lib.searcher_free_results.restype = None
        
        # searcher_get_stats
        self.lib.searcher_get_stats.restype = ctypes.c_void_p
        self.lib.searcher_get_stats.argtypes = [ctypes.c_void_p]
        
        # free_stats
        self.lib.free_stats.argtypes = [ctypes.c_void_p]
        self.lib.free_stats.restype = None
    
    def load_index(self):
        """Загрузка индекса"""
        if self.use_fallback:
            self.fallback_searcher.load_index()
            self.index_loaded = True
            return
        
        try:
            # Проверяем существование директории с индексом
            if not os.path.exists(self.index_dir):
                print(f"⚠ Директория индекса не найдена: {self.index_dir}")
                print("   Создаем тестовые данные...")
                self._create_test_index()
                return
            
            # Загружаем индекс
            index_path = os.path.join(self.index_dir, 'main_index')
            if not os.path.exists(index_path):
                print(f"⚠ Файл индекса не найден: {index_path}")
                print("   Используем первый доступный файл...")
                # Ищем любой файл в директории
                files = os.listdir(self.index_dir)
                if files:
                    index_path = os.path.join(self.index_dir, files[0])
                else:
                    self._create_test_index()
                    return
            
            success = self.lib.searcher_load_index(
                self.searcher_ptr,
                ctypes.c_char_p(index_path.encode('utf-8'))
            )
            
            if success:
                self.index_loaded = True
                print(f"✅ Индекс загружен: {index_path}")
                
                # Получаем статистику
                stats_ptr = self.lib.searcher_get_stats(self.searcher_ptr)
                if stats_ptr:
                    # Предполагаемая структура Stats в C++
                    class Stats(ctypes.Structure):
                        _fields_ = [
                            ('total_documents', ctypes.c_size_t),
                            ('unique_terms', ctypes.c_size_t),
                            ('avg_query_time', ctypes.c_double),
                            ('total_queries', ctypes.c_size_t)
                        ]
                    
                    stats = ctypes.cast(stats_ptr, ctypes.POINTER(Stats)).contents
                    print(f"📊 Статистика: {stats.total_documents} документов")
                    
                    self.lib.free_stats(stats_ptr)
            else:
                print("❌ Ошибка загрузки индекса")
                self._create_test_index()
                
        except Exception as e:
            print(f"❌ Ошибка загрузки индекса: {e}")
            self._create_test_index()
    
    def _create_test_index(self):
        """Создание тестового индекса"""
        print("⚠ Создание тестового индекса...")
        
        from web_searcher import PythonSearcher
        self.fallback_searcher = PythonSearcher()
        self.fallback_searcher._load_test_data()
        self.use_fallback = True
        self.index_loaded = True
    
    def search(self, query: str, limit: int = 50, offset: int = 0):
        """Поиск по запросу"""
        if not self.index_loaded or not query:
            return [], 0, 0
        
        if self.use_fallback:
            results, query_time, total_results = self.fallback_searcher.search(query, limit, offset)
            return results, query_time, total_results
        
        try:
            start_time = time.time()
            
            # Подготавливаем массивы для результатов
            doc_ids = (ctypes.c_uint32 * limit)()
            urls = (ctypes.c_char_p * limit)()
            titles = (ctypes.c_char_p * limit)()
            scores = (ctypes.c_double * limit)()
            
            # Выполняем поиск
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
                # Получаем данные из C++ массивов
                url_str = ctypes.string_at(urls[i]).decode('utf-8') if urls[i] else ""
                title_str = ctypes.string_at(titles[i]).decode('utf-8') if titles[i] else ""
                
                results.append({
                    'doc_id': int(doc_ids[i]),
                    'title': title_str,
                    'url': url_str,
                    'snippet': self._generate_snippet_from_title(title_str, query),
                    'score': float(scores[i]),
                    'source': self._extract_source(url_str)
                })
            
            # Освобождаем память
            self.lib.searcher_free_results(urls, titles, result_count)
            
            # Для упрощения считаем total_results = result_count + offset
            total_results = result_count + offset if result_count == limit else result_count
            
            return results, query_time, total_results
            
        except Exception as e:
            print(f"❌ Ошибка поиска: {e}")
            import traceback
            traceback.print_exc()
            
            # Fallback на Python поисковик
            if not hasattr(self, 'fallback_searcher'):
                from web_searcher import PythonSearcher
                self.fallback_searcher = PythonSearcher()
                self.fallback_searcher._load_test_data()
                self.use_fallback = True
            
            return self.fallback_searcher.search(query, limit, offset)
    
    def _generate_snippet_from_title(self, title: str, query: str) -> str:
        """Генерация сниппета из заголовка"""
        if not title:
            return "Описание недоступно"
        
        query_words = query.lower().split()
        title_lower = title.lower()
        
        # Ищем слова запроса в заголовке
        found_words = []
        for word in query_words:
            if len(word) > 2 and word in title_lower:
                found_words.append(word)
        
        if found_words:
            return f"Заголовок содержит: {', '.join(found_words)}"
        else:
            return title[:100] + "..." if len(title) > 100 else title
    
    def _extract_source(self, url: str) -> str:
        """Извлечение источника из URL"""
        if 'rg62.info' in url:
            return 'RG62.iNFO'
        elif 'kp.ru' in url or 'tula.kp.ru' in url:
            return 'Комсомольская правда'
        else:
            return 'Неизвестно'
    
    def get_index_info(self) -> Dict[str, Any]:
        """Информация об индексе"""
        if self.use_fallback:
            return self.fallback_searcher.get_index_info()
        
        try:
            # Получаем статистику из C++
            stats_ptr = self.lib.searcher_get_stats(self.searcher_ptr)
            if stats_ptr:
                class Stats(ctypes.Structure):
                    _fields_ = [
                        ('total_documents', ctypes.c_size_t),
                        ('unique_terms', ctypes.c_size_t),
                        ('avg_query_time', ctypes.c_double),
                        ('total_queries', ctypes.c_size_t)
                    ]
                
                stats = ctypes.cast(stats_ptr, ctypes.POINTER(Stats)).contents
                
                info = {
                    'documents': stats.total_documents,
                    'tokens': stats.unique_terms * 100,  # Примерная оценка
                    'date': 'C++ индекс',
                    'size': 'N/A'
                }
                
                self.lib.free_stats(stats_ptr)
                return info
            
        except:
            pass
        
        # Fallback
        return {
            'documents': 0,
            'tokens': 0,
            'date': 'Индекс загружается',
            'size': 'N/A'
        }
    
    def __del__(self):
        """Деструктор - освобождение ресурсов"""
        if not self.use_fallback and self.searcher_ptr and self.lib:
            try:
                self.lib.destroy_searcher(self.searcher_ptr)
            except:
                pass
