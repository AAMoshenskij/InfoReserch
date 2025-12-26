#!/usr/bin/env python3
"""
Полный запуск системы ЛР2: краулинг + парсинг + статистика
"""

import sys
import os
import subprocess
import time
import json
from datetime import datetime

def run_command(cmd, description):
    """Запуск команды с выводом"""
    print(f"\n{'='*60}")
    print(f"{description}")
    print(f"{'='*60}")
    print(f"Команда: {cmd}")
    
    start_time = time.time()
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    elapsed = time.time() - start_time
    
    if result.returncode == 0:
        print(f"✓ Успешно ({elapsed:.1f} сек)")
        if result.stdout:
            print(f"Вывод: {result.stdout[:500]}...")
    else:
        print(f"✗ Ошибка ({elapsed:.1f} сек)")
        print(f"STDOUT: {result.stdout}")
        print(f"STDERR: {result.stderr}")
    
    return result.returncode == 0

def check_mongodb():
    """Проверка MongoDB"""
    print(f"\n{'='*60}")
    print("ПРОВЕРКА MONGODB")
    print(f"{'='*60}")
    
    try:
        import pymongo
        client = pymongo.MongoClient('localhost', 27017, serverSelectionTimeoutMS=5000)
        client.admin.command('ping')
        print("✓ MongoDB работает")
        return True
    except Exception as e:
        print(f"✗ MongoDB недоступен: {e}")
        print("Запустите: sudo systemctl start mongod")
        return False

def main():
    """Основная функция"""
    print("=" * 70)
    print("ПОЛНЫЙ ЗАПУСК СИСТЕМЫ ЛР2: ПОИСКОВЫЙ РОБОТ")
    print("=" * 70)
    
    # Проверяем MongoDB
    if not check_mongodb():
        return
    
    # Создаем директории
    os.makedirs('logs', exist_ok=True)
    os.makedirs('data', exist_ok=True)
    
    # 1. Краулинг RG62.iNFO
    success1 = run_command(
        "python3 src/main.py config/config.yaml --site rg62 --max-pages 1",
        "ШАГ 1: КРАУЛИНГ RG62.iNFO (15 страниц)"
    )
    
    if not success1:
        print("Пропускаем RG62.iNFO из-за ошибки")
    
    # Пауза между сайтами
    time.sleep(5)
    
    # 2. Краулинг KP.ru
    success2 = run_command(
        "python3 src/main.py config/config.yaml --site kp --max-pages 1",
        "ШАГ 2: КРАУЛИНГ KP.ru (15 страниц)"
    )
    
    if not success2:
        print("Пропускаем KP.ru из-за ошибки")
    
    # 3. Парсинг всех документов
    success3 = run_command(
        "python3 src/parser/parse_documents.py",
        "ШАГ 3: ПАРСИНГ ДОКУМЕНТОВ"
    )
    
    # 4. Генерация статистики
    success4 = run_command(
        "python3 check_data.py",
        "ШАГ 4: ГЕНЕРАЦИЯ СТАТИСТИКИ"
    )
    
    # 5. Финальный отчет
    print(f"\n{'='*70}")
    print("ФИНАЛЬНЫЙ ОТЧЕТ")
    print(f"{'='*70}")
    
    # Читаем статистику
    try:
        with open('data/db_stats.json', 'r') as f:
            db_stats = json.load(f)
        
        with open('data/parsing_stats.json', 'r') as f:
            parse_stats = json.load(f)
        
        print(f"\n📊 СТАТИСТИКА БАЗЫ ДАННЫХ:")
        print(f"   Всего документов: {db_stats.get('total_documents', 0)}")
        for source, stats in db_stats.get('sources', {}).items():
            print(f"   {source}: {stats.get('count', 0)} документов")
        
        print(f"\n📊 СТАТИСТИКА ПАРСИНГА:")
        print(f"   Всего спаршено: {parse_stats.get('parsed_documents', 0)}")
        print(f"   Завершено: {parse_stats.get('completion_percentage', 0):.1f}%")
        
        if parse_stats.get('parsed_now', 0) > 0:
            print(f"   Обработано сейчас: {parse_stats['parsed_now']}")
            print(f"   Скорость: {parse_stats.get('parsing_rate', 0):.1f} док/сек")
        
    except FileNotFoundError:
        print("Статистические файлы не найдены")
    
    print(f"\n✅ СИСТЕМА ЗАВЕРШИЛА РАБОТУ")
    print(f"📁 Логи: logs/crawler.log")
    print(f"📊 Данные: data/")
    print(f"🗄️  MongoDB: search_engine_db.documents")

if __name__ == '__main__':
    main()