#!/usr/bin/env python3
"""
Веб-интерфейс для поиска (ЛР5) с C++ бэкендом
"""

from flask import Flask, render_template, request, jsonify
import os
import time
from datetime import datetime

# Импортируем C++ поисковик
from cpp_searcher import CppSearcher

# Создаем приложение Flask
app = Flask(__name__, 
           template_folder='templates',
           static_folder='static')

# Глобальный поисковик
print("🚀 Инициализация C++ поисковика...")
searcher = CppSearcher(index_dir='data/index')
searcher.load_index()

@app.route('/')
def index():
    """Главная страница"""
    index_info = searcher.get_index_info()
    return render_template('index.html', index_info=index_info)

@app.route('/search', methods=['GET'])
def search():
    """Обработка поискового запроса"""
    query = request.args.get('q', '').strip()
    page = int(request.args.get('page', 1))
    limit = 50
    offset = (page - 1) * limit
    
    if not query:
        return render_template('results.html', 
                             query='',
                             results=[],
                             page=page,
                             total_pages=0)
    
    start_time = time.time()
    results, query_time, total_results = searcher.search(query, limit, offset)
    elapsed = time.time() - start_time
    
    # Логируем запрос
    print(f"🔍 Поиск: '{query}' - {len(results)} результатов, время: {query_time:.3f}с")
    
    # Рассчитываем общее количество страниц
    total_pages = (total_results + limit - 1) // limit if total_results > 0 else 0
    
    return render_template('results.html',
                         query=query,
                         results=results,
                         page=page,
                         total_pages=total_pages,
                         query_time=query_time,
                         total_results=total_results)

@app.route('/api/search', methods=['GET'])
def api_search():
    """API для поиска (возвращает JSON)"""
    query = request.args.get('q', '').strip()
    limit = int(request.args.get('limit', 10))
    offset = int(request.args.get('offset', 0))
    
    results, query_time, total_results = searcher.search(query, limit, offset)
    
    return jsonify({
        'query': query,
        'time': query_time,
        'count': len(results),
        'total_results': total_results,
        'results': results,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/stats', methods=['GET'])
def api_stats():
    """API для получения статистики"""
    index_info = searcher.get_index_info()
    
    return jsonify({
        'index': index_info,
        'server_time': datetime.now().isoformat(),
        'status': 'ok'
    })

@app.route('/health')
def health():
    """Проверка работоспособности"""
    return jsonify({
        'status': 'ok', 
        'backend': 'C++' if not searcher.use_fallback else 'Python fallback',
        'index_loaded': searcher.index_loaded,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/test')
def test():
    """Тестовая страница для проверки работы"""
    test_queries = [
        "новости",
        "рязани && погода",
        "декабрь || январь",
        "!москва",
        "(новости || события) && рязани"
    ]
    
    results = []
    for query in test_queries:
        start = time.time()
        search_results, query_time, total = searcher.search(query, limit=3)
        elapsed = time.time() - start
        
        results.append({
            'query': query,
            'time': query_time,
            'total': total,
            'results': len(search_results),
            'elapsed': elapsed
        })
    
    return render_template('test.html', 
                         queries=test_queries, 
                         results=results,
                         backend='C++' if not searcher.use_fallback else 'Python')

if __name__ == '__main__':
    # Настройки
    host = os.environ.get('HOST', '0.0.0.0')
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('DEBUG', 'false').lower() == 'true'
    
    print(f"🚀 Запуск веб-сервера на {host}:{port}")
    print(f"🔍 Используется: {'C++ бэкенд' if not searcher.use_fallback else 'Python fallback'}")
    print(f"📊 Индекс: {searcher.index_dir}")
    
    app.run(host=host, port=port, debug=debug)
