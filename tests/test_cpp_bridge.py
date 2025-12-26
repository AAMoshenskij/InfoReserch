#!/usr/bin/env python3
"""
Исправленный тест C++ библиотеки
"""

import ctypes
import os

def test_cpp_library_fixed():
    """Тестирование с правильной работой с памятью"""
    
    lib_path = 'build/libsearch_engine.so'
    if not os.path.exists(lib_path):
        print(f"❌ Библиотека не найдена: {lib_path}")
        return False
    
    try:
        # Загружаем библиотеку
        lib = ctypes.CDLL(lib_path)
        print(f"✅ Библиотека загружена: {lib_path}")
        

        
        # tokenize_text
        lib.tokenize_text.restype = ctypes.POINTER(ctypes.c_char_p)
        lib.tokenize_text.argtypes = [
            ctypes.c_char_p,
            ctypes.POINTER(ctypes.c_int)
        ]
        
        # free_tokens
        lib.free_tokens.argtypes = [
            ctypes.POINTER(ctypes.c_char_p),
            ctypes.c_int
        ]
        lib.free_tokens.restype = None
        
        # stem_word - ВАЖНО: возвращает указатель, который нужно освободить
        lib.stem_word.restype = ctypes.c_void_p  # Изменено на c_void_p
        lib.stem_word.argtypes = [ctypes.c_char_p]
        
        # free_string
        lib.free_string.argtypes = [ctypes.c_void_p]  # Изменено на c_void_p
        lib.free_string.restype = None
        
      
        print("\n🔤 Тестирование токенизатора:")
        test_text = "Машинное обучение помогает компьютерам обучаться."
        print(f"Текст: {test_text}")
        
        text_bytes = test_text.encode('utf-8')
        count = ctypes.c_int(0)
        
        tokens_ptr = lib.tokenize_text(text_bytes, ctypes.byref(count))
        print(f"Найдено токенов: {count.value}")
        
        if tokens_ptr and count.value > 0:
            tokens = []
            for i in range(count.value):
                # Получаем указатель на строку
                token_ptr = tokens_ptr[i]
                if token_ptr:
                    # Преобразуем в строку Python
                    token = ctypes.string_at(token_ptr).decode('utf-8')
                    tokens.append(token)
            
            print(f"Токены: {tokens}")
            
            # Освобождаем память
            lib.free_tokens(tokens_ptr, count)
        else:
            print("❌ Токены не найдены")
        
       
        print("\n✂️ Тестирование стеммера (исправленная версия):")
        test_words = ["бежал", "бежала", "бежали", "обучение", "обучается", "машина"]
        
        for word in test_words:
            try:
                word_bytes = word.encode('utf-8')
                
                # Вызываем stem_word
                result_ptr = lib.stem_word(word_bytes)
                
                if result_ptr:
                    # Преобразуем void* в char*
                    char_ptr = ctypes.cast(result_ptr, ctypes.c_char_p)
                    
                    # Получаем строку
                    stemmed = ctypes.string_at(char_ptr).decode('utf-8')
                    
                    print(f"  {word} -> {stemmed}")
                    
                    # Освобождаем память
                    lib.free_string(result_ptr)
                else:
                    print(f"  {word} -> (null)")
                    
            except Exception as e:
                print(f"  ❌ Ошибка для слова '{word}': {e}")
        
        
        print("\n📈 Тестирование анализа Ципфа:")
        
        # Подготавливаем тестовые токены
        test_tokens = ["машинное", "обучение", "помогает", "компьютерам", "обучаться"]
        
        # Настраиваем analyze_zipf
        lib.analyze_zipf.restype = ctypes.c_void_p
        lib.analyze_zipf.argtypes = [
            ctypes.POINTER(ctypes.c_char_p),
            ctypes.c_int
        ]
        
        # Создаем массив строк
        tokens_array = (ctypes.c_char_p * len(test_tokens))()
        for i, token in enumerate(test_tokens):
            tokens_array[i] = ctypes.c_char_p(token.encode('utf-8'))
        
        # Вызываем функцию
        result_ptr = lib.analyze_zipf(tokens_array, len(test_tokens))
        
        if result_ptr:
            char_ptr = ctypes.cast(result_ptr, ctypes.c_char_p)
            json_str = ctypes.string_at(char_ptr).decode('utf-8')
            
            print(f"Результат: {json_str}")
            
            # Освобождаем память
            lib.free_string(result_ptr)
        
        return True
        
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    test_cpp_library_fixed()