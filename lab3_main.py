#!/usr/bin/env python3
"""
Финальная версия ЛР3 с работающей C++ библиотекой
"""

import os
import json
import time
from datetime import datetime
from pymongo import MongoClient
import matplotlib.pyplot as plt
import numpy as np
import ctypes
from collections import Counter

class CppEngine:
    """Работающий C++ движок"""
    
    def __init__(self):
        self.lib = self._load_library()
        if self.lib:
            self._setup_functions()
            print("✅ C++ движок инициализирован")
        else:
            print("⚠ C++ движок не загружен, используем Python реализации")
    
    def _load_library(self):
        """Загрузка библиотеки"""
        lib_path = 'build/libsearch_engine.so'
        if not os.path.exists(lib_path):
            print(f"Библиотека не найдена: {lib_path}")
            return None
        
        try:
            lib = ctypes.CDLL(lib_path)
            return lib
        except Exception as e:
            print(f"Ошибка загрузки библиотеки: {e}")
            return None
    
    def _setup_functions(self):
        """Настройка функций"""
        # tokenize_text
        self.lib.tokenize_text.restype = ctypes.POINTER(ctypes.c_char_p)
        self.lib.tokenize_text.argtypes = [
            ctypes.c_char_p,
            ctypes.POINTER(ctypes.c_int)
        ]
        
        # free_tokens
        self.lib.free_tokens.argtypes = [
            ctypes.POINTER(ctypes.c_char_p),
            ctypes.c_int
        ]
        self.lib.free_tokens.restype = None
        
        # stem_word
        self.lib.stem_word.restype = ctypes.c_char_p
        self.lib.stem_word.argtypes = [ctypes.c_char_p]
        
        # free_string
        self.lib.free_string.argtypes = [ctypes.c_char_p]
        self.lib.free_string.restype = None
        
        # analyze_zipf
        self.lib.analyze_zipf.restype = ctypes.c_char_p
        self.lib.analyze_zipf.argtypes = [
            ctypes.POINTER(ctypes.c_char_p),
            ctypes.c_int
        ]
    
    def tokenize(self, text: str) -> list:
        """Токенизация через C++"""
        if not self.lib or not text:
            return self._python_tokenize(text)
        
        try:
            text_bytes = text.encode('utf-8')
            count = ctypes.c_int(0)
            
            tokens_ptr = self.lib.tokenize_text(text_bytes, ctypes.byref(count))
            
            if not tokens_ptr or count.value <= 0:
                return []
            
            tokens = []
            for i in range(count.value):
                if tokens_ptr[i]:
                    token_bytes = ctypes.string_at(tokens_ptr[i])
                    tokens.append(token_bytes.decode('utf-8'))
            
            self.lib.free_tokens(tokens_ptr, count)
            return tokens
            
        except Exception as e:
            print(f"Ошибка C++ токенизации: {e}")
            return self._python_tokenize(text)
    
    def stem(self, word: str) -> str:
        """Стемминг через C++"""
        if not self.lib or not word:
            return self._python_stem(word)
        
        try:
            word_bytes = word.encode('utf-8')
            result = self.lib.stem_word(word_bytes)
            
            if result:
                stemmed = ctypes.string_at(result).decode('utf-8')
                self.lib.free_string(result)
                return stemmed
            
        except Exception as e:
            print(f"Ошибка C++ стемминга: {e}")
        
        return self._python_stem(word)
    
    def analyze_zipf(self, tokens: list) -> dict:
        """Анализ Ципфа через C++"""
        if not self.lib or not tokens:
            return self._python_analyze_zipf(tokens)
        
        try:
            # Подготавливаем массив
            tokens_array = (ctypes.c_char_p * len(tokens))()
            for i, token in enumerate(tokens):
                tokens_array[i] = ctypes.c_char_p(token.encode('utf-8'))
            
            # Вызываем
            result = self.lib.analyze_zipf(tokens_array, len(tokens))
            
            if result:
                json_str = ctypes.string_at(result).decode('utf-8')
                self.lib.free_string(result)
                return json.loads(json_str)
            
        except Exception as e:
            print(f"Ошибка C++ анализа Ципфа: {e}")
        
        return self._python_analyze_zipf(tokens)
    
    # Python резервные реализации
    def _python_tokenize(self, text: str) -> list:
        """Python токенизация"""
        import re
        
        if not text:
            return []
        
        text = text.lower()
        text = re.sub(r'[^\w\s-]', ' ', text)
        text = re.sub(r'\d+', ' ', text)
        
        tokens = text.split()
        stop_words = {'и', 'в', 'во', 'не', 'что', 'он', 'на', 'я', 'с', 'со'}
        
        return [t for t in tokens if len(t) > 2 and t not in stop_words]
    
    def _python_stem(self, word: str) -> str:
        """Python стемминг"""
        if not word:
            return ""
        
        word = word.lower()
        
        endings = [
            'ющийся', 'ющий', 'ющая', 'емый', 'ение', 
            'ость', 'ите', 'ишь', 'ать', 'ять', 'ить',
            'ый', 'ий', 'ой', 'ая', 'яя', 'ое', 'ее',
            'ом', 'ем', 'им', 'ым', 'ах', 'ях', 'ых',
            'их', 'а', 'я', 'о', 'е', 'и', 'ы', 'у', 'ю', 'ь'
        ]
        
        for ending in sorted(endings, key=len, reverse=True):
            if word.endswith(ending) and len(word) > len(ending) + 1:
                return word[:-len(ending)]
        
        return word
    
    def _python_analyze_zipf(self, tokens: list) -> dict:
        """Python анализ Ципфа"""
        if not tokens:
            return {
                'total_terms': 0,
                'unique_terms': 0,
                'k_estimate': 0,
                'top_terms': []
            }
        
        freq = Counter(tokens)
        ranked = freq.most_common()
        
        # Расчет отклонений
        deviations = []
        if ranked:
            k = ranked[0][1]
            for rank, (_, freq_actual) in enumerate(ranked[:50], 1):
                freq_predicted = k / rank
                if freq_actual > 0:
                    deviation = abs(freq_actual - freq_predicted) / freq_actual
                    deviations.append(deviation)
        
        avg_deviation = sum(deviations) / len(deviations) * 100 if deviations else 0
        
        return {
            'total_terms': len(tokens),
            'unique_terms': len(ranked),
            'k_estimate': ranked[0][1] if ranked else 0,
            'average_deviation': avg_deviation,
            'top_terms': ranked[:20]
        }

def main():
    """Основная функция"""
    
    print("\n" + "="*70)
    print("ЛАБОРАТОРНАЯ РАБОТА 3 - ФИНАЛЬНАЯ ВЕРСИЯ")
    print("Токенизация, Закон Ципфа и Стемминг")
    print("="*70)
    
    # Создаем директории
    os.makedirs('data', exist_ok=True)
    
    # Инициализируем C++ движок
    print("\n🔧 Инициализация C++ движка...")
    engine = CppEngine()
    use_cpp = engine.lib is not None
    
    # Загружаем документы
    print("\n📥 Загрузка документов...")
    texts = load_documents(limit=50)
    print(f"Загружено {len(texts)} документов")
    
    if not texts:
        print("❌ Нет документов для обработки")
        return
    
    # 1. ТОКЕНИЗАЦИЯ
    print("\n" + "="*60)
    print("🔤 ТОКЕНИЗАЦИЯ")
    print("="*60)
    
    all_tokens = []
    token_stats = []
    
    start_time = time.time()
    
    for i, text in enumerate(texts):
        if i % 10 == 0:
            print(f"  Токенизация документа {i+1}/{len(texts)}")
        
        tokens = engine.tokenize(text)
        all_tokens.extend(tokens)
        
        # Статистика для первых 3 документов
        if i < 3:
            token_stats.append({
                'doc_id': i,
                'tokens_count': len(tokens),
                'tokens_sample': tokens[:10] if tokens else []
            })
    
    tokenization_time = time.time() - start_time
    
    # Проверяем результат
    if not all_tokens:
        print("\n❌ КРИТИЧЕСКАЯ ОШИБКА: Не найдено ни одного токена!")
        print("\nДиагностика:")
        print(f"Используется: {'C++' if use_cpp else 'Python'}")
        print(f"Количество документов: {len(texts)}")
        print(f"Пример текста (первые 200 символов):")
        print(texts[0][:200] if texts else "Нет текста")
        return
    
    # Статистика
    total_tokens = len(all_tokens)
    unique_tokens = len(set(all_tokens))
    avg_token_length = sum(len(t) for t in all_tokens) / total_tokens
    
    print(f"\n📊 РЕЗУЛЬТАТЫ ТОКЕНИЗАЦИИ:")
    print(f"   Использован: {'C++ движок' if use_cpp else 'Python'}")
    print(f"   Всего токенов: {total_tokens:,}")
    print(f"   Уникальных токенов: {unique_tokens:,}")
    print(f"   Средняя длина токена: {avg_token_length:.2f}")
    print(f"   Время обработки: {tokenization_time:.2f} сек")
    if tokenization_time > 0:
        print(f"   Скорость: {total_tokens / tokenization_time:.0f} токенов/сек")
    
    # 2. ЗАКОН ЦИПФА
    print("\n" + "="*60)
    print("📈 ЗАКОН ЦИПФА")
    print("="*60)
    
    # Для анализа берем до 10000 токенов (для скорости)
    analysis_tokens = all_tokens[:10000] if len(all_tokens) > 10000 else all_tokens
    
    start_time = time.time()
    zipf_result = engine.analyze_zipf(analysis_tokens)
    zipf_time = time.time() - start_time
    
    # Дополняем результат отклонениями
    if 'average_deviation' not in zipf_result:
        # Рассчитываем отклонения
        freq = Counter(analysis_tokens)
        ranked = freq.most_common()
        
        if ranked:
            k = ranked[0][1]
            deviations = []
            for rank, (_, freq_actual) in enumerate(ranked[:50], 1):
                freq_predicted = k / rank
                if freq_actual > 0:
                    deviation = abs(freq_actual - freq_predicted) / freq_actual
                    deviations.append(deviation)
            
            zipf_result['average_deviation'] = sum(deviations) / len(deviations) * 100 if deviations else 0
    
    # Визуализация
    if zipf_result.get('top_terms'):
        plot_zipf_law(zipf_result)
    
    print(f"\n📊 РЕЗУЛЬТАТЫ АНАЛИЗА ЦИПФА:")
    print(f"   Анализировано токенов: {len(analysis_tokens):,}")
    print(f"   Уникальных терминов: {zipf_result.get('unique_terms', 0):,}")
    print(f"   Константа k: {zipf_result.get('k_estimate', 0):.2f}")
    print(f"   Среднее отклонение: {zipf_result.get('average_deviation', 0):.1f}%")
    print(f"   Время анализа: {zipf_time:.2f} сек")
    
    if zipf_result.get('top_terms'):
        print(f"\n🏆 ТОП-10 ТЕРМИНОВ:")
        for i, (term, freq) in enumerate(zipf_result['top_terms'][:10], 1):
            print(f"   {i:2}. {term:20} - {freq:6}")
    
    # 3. СТЕММИНГ
    print("\n" + "="*60)
    print("✂️  СТЕММИНГ")
    print("="*60)
    
    # Берем уникальные токены для анализа
    unique_token_list = list(set(all_tokens))
    sample_size = min(500, len(unique_token_list))
    sample_tokens = unique_token_list[:sample_size]
    
    print(f"  Всего уникальных токенов: {len(unique_token_list)}")
    print(f"  Анализируем выборку из {sample_size} токенов")
    
    start_time = time.time()
    stemmed_results = []
    stem_groups = {}
    
    for i, token in enumerate(sample_tokens):
        if i % 50 == 0:
            print(f"  Стемминг токена {i+1}/{sample_size}")
        
        stem = engine.stem(token)
        stemmed_results.append((token, stem))
        
        # Группируем
        if stem not in stem_groups:
            stem_groups[stem] = []
        stem_groups[stem].append(token)
    
    stemming_time = time.time() - start_time
    
    # Анализ результатов
    stems = [stem for _, stem in stemmed_results]
    unique_stems = len(set(stems))
    
    # Самые большие группы
    large_groups = sorted(
        [(stem, words) for stem, words in stem_groups.items() if len(words) > 1],
        key=lambda x: len(x[1]),
        reverse=True
    )[:10]
    
    reduction_percent = (1 - unique_stems / len(sample_tokens)) * 100
    
    print(f"\n📊 РЕЗУЛЬТАТЫ СТЕММИНГА:")
    print(f"   Исходных токенов: {len(sample_tokens)}")
    print(f"   Уникальных стемов: {unique_stems}")
    print(f"   Сокращение словаря: {reduction_percent:.1f}%")
    print(f"   Время обработки: {stemming_time:.2f} сек")
    
    # Примеры неудачного стемминга
    bad_stems = [(orig, stem) for orig, stem in stemmed_results if len(stem) < 2 or stem == orig[:2]]
    if bad_stems:
        print(f"\n⚠ ПРИМЕРЫ НЕУДАЧНОГО СТЕММИНГА:")
        for orig, stem in bad_stems[:5]:
            print(f"   '{orig}' -> '{stem}'")
    
    if large_groups:
        print(f"\n👥 ПРИМЕРЫ ГРУПП СТЕМОВ:")
        for i, (stem, words) in enumerate(large_groups[:3], 1):
            sample = ', '.join(words[:3])
            print(f"   {i}. '{stem}' → {sample} ({len(words)} слов)")
    
    # 4. СОХРАНЕНИЕ РЕЗУЛЬТАТОВ
    print("\n" + "="*60)
    print("💾 СОХРАНЕНИЕ РЕЗУЛЬТАТОВ")
    print("="*60)
    
    # Сохраняем все результаты
    all_results = {
        'tokenization': {
            'total_tokens': total_tokens,
            'unique_tokens': unique_tokens,
            'avg_token_length': avg_token_length,
            'processing_time': tokenization_time,
            'documents_processed': len(texts),
            'implementation': 'C++' if use_cpp else 'Python',
            'sample_stats': token_stats
        },
        'zipf_law': zipf_result,
        'stemming': {
            'original_tokens': len(sample_tokens),
            'stemmed_unique': unique_stems,
            'reduction_percent': reduction_percent,
            'processing_time': stemming_time,
            'large_groups': [
                {'stem': stem, 'words': words[:5], 'count': len(words)}
                for stem, words in large_groups[:5]
            ],
            'sample_stems': stemmed_results[:20]
        },
        'metadata': {
            'date': datetime.now().isoformat(),
            'cpp_available': use_cpp,
            'documents_count': len(texts),
            'total_documents_analyzed': len(texts)
        }
    }
    
    with open('data/lab3_final_results.json', 'w', encoding='utf-8') as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    
    # Примеры токенов
    with open('data/final_tokens_example.txt', 'w', encoding='utf-8') as f:
        f.write("ПРИМЕРЫ ТОКЕНОВ\n")
        f.write("="*50 + "\n\n")
        f.write(f"Всего токенов: {total_tokens}\n")
        f.write(f"Уникальных токенов: {unique_tokens}\n")
        f.write(f"Средняя длина: {avg_token_length:.2f}\n\n")
        f.write("Первые 200 токенов:\n")
        f.write("-"*30 + "\n")
        for i, token in enumerate(all_tokens[:200], 1):
            f.write(f"{i:3}. {token}\n")
    
    # Примеры стемминга
    with open('data/final_stemming_example.txt', 'w', encoding='utf-8') as f:
        f.write("ПРИМЕРЫ СТЕММИНГА\n")
        f.write("="*50 + "\n\n")
        
        f.write("Успешные примеры:\n")
        f.write("-"*30 + "\n")
        successful = [(o, s) for o, s in stemmed_results if o != s and len(s) > 2]
        for orig, stem in successful[:30]:
            f.write(f"{orig:20} → {stem}\n")
        
        if large_groups:
            f.write("\n\nГРУППЫ СТЕМОВ:\n")
            f.write("="*50 + "\n\n")
            for group in large_groups[:5]:
                f.write(f"Основа: '{group[0]}' ({len(group[1])} слов)\n")
                f.write(f"Слова: {', '.join(group[1][:8])}")
                if len(group[1]) > 8:
                    f.write(f" ... и еще {len(group[1]) - 8} слов")
                f.write("\n\n")
    
    print("\n📁 ФАЙЛЫ СОХРАНЕНЫ:")
    print("  • data/lab3_final_results.json")
    if zipf_result.get('top_terms'):
        print("  • data/final_zipf_law.png")
    print("  • data/final_tokens_example.txt")
    print("  • data/final_stemming_example.txt")
    
    # 5. АНАЛИЗ И ВЫВОДЫ
    print("\n" + "="*70)
    print("📊 АНАЛИЗ РЕЗУЛЬТАТОВ")
    print("="*70)
    
    # Качество токенизации
    print(f"\n🔤 КАЧЕСТВО ТОКЕНИЗАЦИИ:")
    print(f"   • Использован: {'C++ библиотека' if use_cpp else 'Python реализация'}")
    print(f"   • Токенов на документ: {total_tokens / len(texts):.0f}")
    print(f"   • Лексическое разнообразие: {unique_tokens / total_tokens:.3f}")
    
    # Качество закона Ципфа
    deviation = zipf_result.get('average_deviation', 100)
    print(f"\n📈 КАЧЕСТВО ЗАКОНА ЦИПФА:")
    print(f"   • Константа k: {zipf_result.get('k_estimate', 0):.2f}")
    print(f"   • Отклонение от идеала: {deviation:.1f}%")
    
    if deviation < 15:
        print("   ✅ Отличное соответствие закону Ципфа")
        zipf_quality = "отличное"
    elif deviation < 25:
        print("   ⚠ Хорошее соответствие")
        zipf_quality = "хорошее"
    elif deviation < 35:
        print("   △ Удовлетворительное соответствие")
        zipf_quality = "удовлетворительное"
    else:
        print("   ❌ Значительное расхождение")
        zipf_quality = "плохое"
    
    # Качество стемминга
    print(f"\n✂️  КАЧЕСТВО СТЕММИНГА:")
    print(f"   • Сокращение словаря: {reduction_percent:.1f}%")
    
    if reduction_percent > 30:
        print("   ✅ Отличная эффективность")
        stem_quality = "отличная"
    elif reduction_percent > 20:
        print("   ⚠ Хорошая эффективность")
        stem_quality = "хорошая"
    elif reduction_percent > 10:
        print("   △ Удовлетворительная эффективность")
        stem_quality = "удовлетворительная"
    else:
        print("   ❌ Низкая эффективность")
        stem_quality = "низкая"
    
    # Производительность
    print(f"\n⚡ ПРОИЗВОДИТЕЛЬНОСТЬ:")
    if tokenization_time > 0:
        speed = total_tokens / tokenization_time
        print(f"   • Скорость токенизации: {speed:.0f} токенов/сек")
        print(f"   • Время обработки: {tokenization_time + zipf_time + stemming_time:.2f} сек")
    
    # 6. ВЫВОДЫ ДЛЯ ОТЧЕТА
    print("\n" + "="*70)
    print("📝 ВЫВОДЫ ДЛЯ ОТЧЕТА")
    print("="*70)
    
    print(f"\n1. ТОКЕНИЗАЦИЯ:")
    print(f"   • Обработано документов: {len(texts)}")
    print(f"   • Извлечено токенов: {total_tokens:,}")
    print(f"   • Уникальных токенов: {unique_tokens:,}")
    print(f"   • Средняя длина токена: {avg_token_length:.2f} символов")
    
    print(f"\n2. ЗАКОН ЦИПФА:")
    print(f"   • Константа k: {zipf_result.get('k_estimate', 0):.2f}")
    print(f"   • Качество соответствия: {zipf_quality}")
    print(f"   • Отклонение: {deviation:.1f}%")
    
    print(f"\n3. СТЕММИНГ:")
    print(f"   • Анализировано токенов: {len(sample_tokens)}")
    print(f"   • Получено стемов: {unique_stems}")
    print(f"   • Эффективность: {stem_quality}")
    print(f"   • Сокращение словаря: {reduction_percent:.1f}%")
    
    print(f"\n4. ТЕХНИЧЕСКИЕ ДЕТАЛИ:")
    print(f"   • Использована C++ библиотека: {'да' if use_cpp else 'нет'}")
    print(f"   • Документов в корпусе: {len(texts)}")
    print(f"   • Время выполнения: {tokenization_time + zipf_time + stemming_time:.2f} сек")
    
    print(f"\n5. РЕКОМЕНДАЦИИ:")
    print("   • Для улучшения стемминга: настроить правила удаления окончаний")
    print("   • Для увеличения скорости: использовать многопоточность")
    print("   • Для улучшения качества: добавить нормализацию слов")
    
    print("\n" + "="*70)
    print("✅ ЛАБОРАТОРНАЯ РАБОТА 3 УСПЕШНО ЗАВЕРШЕНА!")
    print("="*70)

def load_documents(limit=50):
    """Загрузка документов"""
    try:
        client = MongoClient('localhost', 27017, serverSelectionTimeoutMS=5000)
        client.admin.command('ping')
        
        db = client['search_engine_db']
        collection = db['documents']
        
        # Ищем документы с текстом
        query = {
            'parsed': True,
            'text': {'$exists': True, '$ne': '', '$type': 'string'}
        }
        
        documents = list(collection.find(query).limit(limit))
        
        if not documents:
            # Пробуем без фильтра по parsed
            query = {'text': {'$exists': True, '$ne': ''}}
            documents = list(collection.find(query).limit(limit))
        
        if documents:
            texts = []
            for doc in documents:
                text = doc.get('text', '')
                if isinstance(text, str) and len(text.strip()) > 50:
                    texts.append(text.strip())
            
            return texts
        
        return []
        
    except Exception as e:
        print(f"Ошибка загрузки документов: {e}")
        return get_fallback_data()

def get_fallback_data():
    """Резервные данные"""
    return [
        "Машинное обучение представляет собой метод анализа данных, который автоматизирует построение аналитических моделей.",
        "Нейронные сети имитируют работу человеческого мозга и состоят из взаимосвязанных узлов.",
        "Обработка естественного языка включает задачи токенизации, стемминга и синтаксического анализа.",
        "Поисковые системы используют индексацию для быстрого поиска информации в документах.",
        "Алгоритмы машинного обучения требуют больших объемов данных для эффективного обучения."
    ]

def plot_zipf_law(zipf_data: dict):
    """Визуализация закона Ципфа"""
    if 'top_terms' not in zipf_data or not zipf_data['top_terms']:
        return
    
    terms = zipf_data['top_terms']
    ranks = list(range(1, len(terms) + 1))
    frequencies = [freq for _, freq in terms]
    
    # Теоретическая линия Ципфа
    k = zipf_data.get('k_estimate', frequencies[0])
    zipf_line = [k / r for r in ranks]
    
    # График
    plt.figure(figsize=(12, 8))
    
    # 1. Основной график
    plt.subplot(2, 2, 1)
    plt.plot(ranks, frequencies, 'b-', linewidth=2, alpha=0.7, label='Фактические данные')
    plt.plot(ranks, zipf_line, 'r--', linewidth=2, alpha=0.7, label='Закон Ципфа (k/r)')
    plt.xlabel('Ранг')
    plt.ylabel('Частота')
    plt.title('Распределение частот слов')
    plt.legend()
    plt.grid(True, alpha=0.3)
    
    # 2. Логарифмический график
    plt.subplot(2, 2, 2)
    plt.loglog(ranks, frequencies, 'bo', alpha=0.6, label='Фактические данные')
    plt.loglog(ranks, zipf_line, 'r-', alpha=0.7, label='Закон Ципфа')
    plt.xlabel('log(Ранг)')
    plt.ylabel('log(Частота)')
    plt.title('Закон Ципфа (логарифмическая шкала)')
    plt.legend()
    plt.grid(True, alpha=0.3)
    
    # 3. Top-20 терминов
    plt.subplot(2, 2, 3)
    top_n = min(20, len(terms))
    top_terms = [term for term, _ in terms[:top_n]]
    top_freqs = [freq for _, freq in terms[:top_n]]
    
    bars = plt.bar(range(top_n), top_freqs, alpha=0.7, color='steelblue')
    plt.xlabel('Термин')
    plt.ylabel('Частота')
    plt.title(f'Топ-{top_n} терминов')
    plt.xticks(range(top_n), top_terms, rotation=45, ha='right', fontsize=8)
    
    # Добавляем значения
    for i, bar in enumerate(bars):
        height = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2., height + 0.1,
                f'{int(height)}', ha='center', va='bottom', fontsize=7)
    
    # 4. Информационная панель
    plt.subplot(2, 2, 4)
    plt.axis('off')
    
    info_text = (
        f"Всего терминов: {zipf_data.get('total_terms', 0):,}\n"
        f"Уникальных терминов: {zipf_data.get('unique_terms', 0):,}\n"
        f"Константа Ципфа (k): {k:.2f}\n"
        f"Среднее отклонение: {zipf_data.get('average_deviation', 0):.1f}%\n"
    )
    
    deviation = zipf_data.get('average_deviation', 100)
    if deviation < 15:
        info_text += "✓ Отличное соответствие"
    elif deviation < 25:
        info_text += "○ Хорошее соответствие"
    elif deviation < 35:
        info_text += "△ Удовлетворительное"
    else:
        info_text += "⚠ Значительное расхождение"
    
    plt.text(0.1, 0.5, info_text, fontsize=10,
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
    
    plt.suptitle('Анализ закона Ципфа для корпуса документов', fontsize=14, y=1.02)
    plt.tight_layout()
    plt.savefig('data/final_zipf_law.png', dpi=150, bbox_inches='tight')
    plt.close()

if __name__ == '__main__':
    main()
