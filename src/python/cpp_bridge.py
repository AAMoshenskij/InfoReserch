#!/usr/bin/env python3
"""
Python интерфейс для C++ библиотеки
"""

import ctypes
import os
import json
from typing import List, Dict, Any

class CPPBridge:
    """Мост для C++ библиотеки"""
    
    def __init__(self, lib_path=None):
        self.lib_path = lib_path or self._find_library()
        self.lib = self._load_library()
    
    def _find_library(self):
        """Поиск библиотеки"""
        possible_paths = [
            'build/libsearch_engine.so',
            'libsearch_engine.so',
            '../build/libsearch_engine.so',
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                return os.path.abspath(path)
        
        return None
    
    def _load_library(self):
        """Загрузка библиотеки"""
        if not self.lib_path:
            print("Библиотека не найдена")
            return None
        
        try:
            lib = ctypes.CDLL(self.lib_path)
            print(f"Библиотека загружена: {self.lib_path}")
            return lib
        except Exception as e:
            print(f"Ошибка загрузки библиотеки: {e}")
            return None
    
    def tokenize(self, text: str) -> List[str]:
        """Токенизация текста"""
        if not self.lib:
            return self._python_tokenize(text)
        
        try:
            # Настраиваем функцию
            self.lib.tokenize_text.restype = ctypes.POINTER(ctypes.c_char_p)
            self.lib.tokenize_text.argtypes = [
                ctypes.c_char_p,
                ctypes.POINTER(ctypes.c_int)
            ]
            
            self.lib.free_tokens.argtypes = [
                ctypes.POINTER(ctypes.c_char_p),
                ctypes.c_int
            ]
            
            # Вызываем
            text_bytes = text.encode('utf-8')
            count = ctypes.c_int(0)
            
            tokens_ptr = self.lib.tokenize_text(text_bytes, ctypes.byref(count))
            
            if not tokens_ptr:
                return []
            
            # Читаем результат
            tokens = []
            for i in range(count.value):
                if tokens_ptr[i]:
                    token = ctypes.string_at(tokens_ptr[i]).decode('utf-8')
                    tokens.append(token)
            
            # Освобождаем память
            self.lib.free_tokens(tokens_ptr, count)
            
            return tokens
            
        except Exception as e:
            print(f"Ошибка токенизации C++: {e}")
            return self._python_tokenize(text)
    
    def stem(self, word: str) -> str:
        """Стемминг слова"""
        if not self.lib:
            return self._python_stem(word)
        
        try:
            # Настраиваем функцию
            self.lib.stem_word.restype = ctypes.c_char_p
            self.lib.stem_word.argtypes = [ctypes.c_char_p]
            
            self.lib.free_string.argtypes = [ctypes.c_char_p]
            
            # Вызываем
            word_bytes = word.encode('utf-8')
            result = self.lib.stem_word(word_bytes)
            
            if result:
                stemmed = ctypes.string_at(result).decode('utf-8')
                self.lib.free_string(result)
                return stemmed
            
        except Exception as e:
            print(f"Ошибка стемминга C++: {e}")
        
        return word
    
    def analyze_zipf(self, tokens: List[str]) -> Dict[str, Any]:
        """Анализ закона Ципфа"""
        if not self.lib or not tokens:
            return self._python_zipf(tokens)
        
        try:
            # Настраиваем функцию
            self.lib.analyze_zipf.restype = ctypes.c_char_p
            self.lib.analyze_zipf.argtypes = [
                ctypes.POINTER(ctypes.c_char_p),
                ctypes.c_int
            ]
            
            # Подготавливаем массив токенов
            tokens_array = (ctypes.c_char_p * len(tokens))()
            for i, token in enumerate(tokens):
                tokens_array[i] = ctypes.c_char_p(token.encode('utf-8'))
            
            # Вызываем
            result = self.lib.analyze_zipf(tokens_array, len(tokens))
            
            if result:
                result_str = ctypes.string_at(result).decode('utf-8')
                self.lib.free_string(result)
                return json.loads(result_str)
            
        except Exception as e:
            print(f"Ошибка анализа Ципфа C++: {e}")
        
        return self._python_zipf(tokens)
    
    # Python реализации
    def _python_tokenize(self, text: str) -> List[str]:
        """Python реализация токенизации"""
        import re
        tokens = re.findall(r'\b\w+\b', text.lower())
        return [t for t in tokens if len(t) > 1]
    
    def _python_stem(self, word: str) -> str:
        """Python реализация стемминга"""
        word = word.lower()
        
        endings = [
            'ость', 'ний', 'ный', 'ая', 'яя', 'ое', 'ее',
            'ый', 'ий', 'ой', 'ом', 'ем', 'им', 'ым',
            'ах', 'ях', 'ых', 'их', 'а', 'я', 'о', 'е', 'и', 'ы', 'у', 'ю', 'ь'
        ]
        
        for ending in endings:
            if word.endswith(ending):
                return word[:-len(ending)]
        
        return word
    
    def _python_zipf(self, tokens: List[str]) -> Dict[str, Any]:
        """Python реализация анализа Ципфа"""
        from collections import Counter
        
        if not tokens:
            return {}
        
        freq = Counter(tokens)
        ranked = freq.most_common()
        
        return {
            'total_terms': len(tokens),
            'unique_terms': len(ranked),
            'k_estimate': ranked[0][1] if ranked else 0,
            'top_terms': ranked[:20]
        }