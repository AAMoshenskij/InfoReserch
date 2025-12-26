#!/usr/bin/env python3
"""
Интеграция C++ компонентов для ЛР3
"""

import ctypes
import os
import json
from typing import List, Dict, Any
import subprocess

class CppIntegration:
    """Интеграция C++ токенизатора, стеммера и анализатора Ципфа"""
    
    def __init__(self):
        self.lib_path = self._find_or_build_library()
        self.lib = self._load_library()
        
    def _find_or_build_library(self) -> str:
        """Поиск или сборка C++ библиотеки"""
        # Проверяем существующие пути
        possible_paths = [
            'build/libsearch_engine.so',
            'build/libsearch_engine.dylib',
            'build/search_engine.dll',
            '../build/libsearch_engine.so',
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                return os.path.abspath(path)
        
        # Если библиотека не найдена, пытаемся собрать
        print("C++ библиотека не найдена, пытаемся собрать...")
        return self._build_library()
    
    def _build_library(self) -> str:
        """Сборка C++ библиотеки через CMake"""
        try:
            # Создаем build директорию
            build_dir = 'build'
            os.makedirs(build_dir, exist_ok=True)
            
            # Команды CMake
            cmake_cmd = ['cmake', '..', '-DCMAKE_BUILD_TYPE=Release']
            build_cmd = ['cmake', '--build', '.']
            
            # Запускаем из build директории
            original_dir = os.getcwd()
            os.chdir(build_dir)
            
            # Конфигурация
            result = subprocess.run(cmake_cmd, capture_output=True, text=True)
            if result.returncode != 0:
                print(f"CMake ошибка: {result.stderr}")
                return ""
            
            # Сборка
            result = subprocess.run(build_cmd, capture_output=True, text=True)
            os.chdir(original_dir)
            
            if result.returncode != 0:
                print(f"Сборка ошибка: {result.stderr}")
                return ""
            
            # Проверяем результат
            lib_path = os.path.join(build_dir, 'libsearch_engine.so')
            if os.path.exists(lib_path):
                print(f"Библиотека собрана: {lib_path}")
                return lib_path
            
        except Exception as e:
            print(f"Ошибка сборки: {e}")
        
        return ""
    
    def _load_library(self):
        """Загрузка C++ библиотеки"""
        if not self.lib_path:
            print("Не удалось найти или собрать библиотеку")
            return None
        
        try:
            lib = ctypes.CDLL(self.lib_path)
            print(f"Библиотека загружена: {self.lib_path}")
            return lib
        except Exception as e:
            print(f"Ошибка загрузки библиотеки: {e}")
            return None
    
    def tokenize(self, text: str) -> List[str]:
        """Токенизация текста через C++"""
        if not self.lib:
            return self._fallback_tokenize(text)
        
        try:
            # Настраиваем сигнатуру функции
            tokenize_func = self.lib.tokenize_text
            tokenize_func.restype = ctypes.POINTER(ctypes.c_char_p)
            tokenize_func.argtypes = [
                ctypes.c_char_p,  # text
                ctypes.POINTER(ctypes.c_int)  # token count
            ]
            
            # Вызов
            text_bytes = text.encode('utf-8')
            count = ctypes.c_int(0)
            
            result_ptr = tokenize_func(text_bytes, ctypes.byref(count))
            
            # Преобразование результата
            tokens = []
            for i in range(count.value):
                token = result_ptr[i].decode('utf-8')
                tokens.append(token)
            
            # Освобождение памяти
            free_func = self.lib.free_tokens
            free_func.argtypes = [ctypes.POINTER(ctypes.c_char_p), ctypes.c_int]
            free_func(result_ptr, count)
            
            return tokens
            
        except Exception as e:
            print(f"Ошибка токенизации C++: {e}")
            return self._fallback_tokenize(text)
    
    def stem(self, word: str) -> str:
        """Стемминг слова через C++"""
        if not self.lib:
            return self._fallback_stem(word)
        
        try:
            stem_func = self.lib.stem_word
            stem_func.restype = ctypes.c_char_p
            stem_func.argtypes = [ctypes.c_char_p]
            
            word_bytes = word.encode('utf-8')
            result = stem_func(word_bytes)
            
            if result:
                return result.decode('utf-8')
            
        except Exception as e:
            print(f"Ошибка стемминга C++: {e}")
        
        return word
    
    def analyze_zipf(self, tokens: List[str]) -> Dict[str, Any]:
        """Анализ закона Ципфа через C++"""
        if not self.lib or len(tokens) == 0:
            return self._fallback_zipf(tokens)
        
        try:
            # Подготовка массива строк
            tokens_array = (ctypes.c_char_p * len(tokens))()
            for i, token in enumerate(tokens):
                tokens_array[i] = ctypes.c_char_p(token.encode('utf-8'))
            
            # Настройка функции
            zipf_func = self.lib.analyze_zipf
            zipf_func.restype = ctypes.c_char_p
            zipf_func.argtypes = [
                ctypes.POINTER(ctypes.c_char_p),  # tokens
                ctypes.c_int                      # count
            ]
            
            # Вызов
            result = zipf_func(tokens_array, len(tokens))
            
            if result:
                result_str = result.decode('utf-8')
                # Освобождение памяти
                free_func = self.lib.free_string
                free_func.argtypes = [ctypes.c_char_p]
                free_func(result)
                
                return json.loads(result_str)
            
        except Exception as e:
            print(f"Ошибка анализа Ципфа C++: {e}")
        
        return self._fallback_zipf(tokens)
    
    # Fallback методы на Python
    def _fallback_tokenize(self, text: str) -> List[str]:
        """Резервная токенизация на Python"""
        import re
        tokens = re.findall(r'\b\w+\b', text.lower())
        # Фильтрация коротких токенов
        return [t for t in tokens if len(t) > 1]
    
    def _fallback_stem(self, word: str) -> str:
        """Резервный стемминг на Python"""
        # Простой стеммер Портера для русского языка
        word = word.lower()
        
        # Удаление окончаний
        endings = ['ия', 'ие', 'ии', 'ий', 'ем', 'ам', 'ом', 'ой', 'ей', 
                  'ые', 'ие', 'ой', 'ей', 'ом', 'ем', 'ам', 'ями', 'ями',
                  'ь', 'и', 'ы', 'а', 'я', 'о', 'е', 'у', 'ю']
        
        for ending in sorted(endings, key=len, reverse=True):
            if word.endswith(ending):
                return word[:-len(ending)]
        
        return word
    
    def _fallback_zipf(self, tokens: List[str]) -> Dict[str, Any]:
        """Резервный анализ Ципфа на Python"""
        from collections import Counter
        import math
        
        if not tokens:
            return {"error": "Нет токенов для анализа"}
        
        # Частотное распределение
        freq = Counter(tokens)
        ranked = freq.most_common()
        
        result = {
            "total_terms": len(tokens),
            "unique_terms": len(ranked),
            "top_terms": ranked[:20],
            "k_estimate": ranked[0][1] if ranked else 0
        }
        
        # Расчет отклонений от закона Ципфа
        if len(ranked) > 1:
            k = result["k_estimate"]
            deviations = []
            
            for rank, (_, freq_actual) in enumerate(ranked[:100], 1):
                freq_predicted = k / rank
                if freq_actual > 0:
                    deviation = abs(freq_actual - freq_predicted) / freq_actual
                    deviations.append(deviation)
            
            if deviations:
                result["avg_deviation"] = sum(deviations) / len(deviations) * 100
        
        return result