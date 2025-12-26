#include "searcher.h"
#include "storage.h"
#include <algorithm>
#include <iostream>
#include <fstream>
#include <cstring>
#include <ctime>
#include <set>
#include <cstdlib>
#include <vector>
#include <string>
#include <unordered_map>
#include <memory>

using namespace std;

Searcher::Searcher() : total_query_time_(0) {
    stats_ = {0, 0, 0.0, 0};
}

Searcher::~Searcher() {}

bool Searcher::loadIndex(const std::string& index_dir) {
    try {
        cout << "🔍 Загрузка индекса из: " << index_dir << endl;
        
        // 1. Загружаем заголовок индекса
        string header_file = index_dir + "/index_header.bin";
        if (!loadIndexHeader(header_file)) {
            cerr << "❌ Не удалось загрузить заголовок индекса" << endl;
            return false;
        }
        
        // 2. Загружаем документы (прямой индекс)
        string doc_store_file = index_dir + "/document_store.bin";
        if (!loadDocumentStore(doc_store_file)) {
            cerr << "❌ Не удалось загрузить документы" << endl;
            return false;
        }
        
        // 3. Загружаем обратный индекс
        string posting_headers = index_dir + "/posting_headers.bin";
        string inverted_index = index_dir + "/inverted_index.bin";
        if (!loadInvertedIndex(posting_headers, inverted_index)) {
            cerr << "❌ Не удалось загрузить обратный индекс" << endl;
            return false;
        }
        
        // 4. Загружаем словарь терминов
        string terms_file = index_dir + "/terms.bin";
        loadTermDictionary(terms_file);
        
        cout << "✅ Индекс успешно загружен" << endl;
        cout << "   📊 Документов: " << stats_.total_documents << endl;
        cout << "   🔤 Уникальных терминов: " << stats_.unique_terms << endl;
        
        return true;
        
    } catch (const exception& e) {
        cerr << "❌ Критическая ошибка загрузки индекса: " << e.what() << endl;
        return false;
    }
}

bool Searcher::loadIndexHeader(const std::string& filename) {
    try {
        ifstream file(filename, ios::binary);
        if (!file) {
            cerr << "Файл не найден: " << filename << endl;
            return false;
        }
        
        storage::IndexHeader header;
        file.read(reinterpret_cast<char*>(&header), sizeof(header));
        
        // Проверяем магическое число
        if (strncmp(header.magic, "SEARCHIDX", 8) != 0) {
            cerr << "Неверный формат файла индекса" << endl;
            return false;
        }
        
        stats_.total_documents = header.doc_count;
        stats_.unique_terms = header.term_count;
        
        cout << "📊 Статистика индекса:" << endl;
        cout << "   Версия: " << header.version << endl;
        cout << "   Документов: " << header.doc_count << endl;
        cout << "   Уникальных терминов: " << header.term_count << endl;
        cout << "   Всего токенов: " << header.total_tokens << endl;
        cout << "   Создан: " << header.timestamp << endl;
        
        return true;
        
    } catch (const exception& e) {
        cerr << "Ошибка чтения заголовка индекса: " << e.what() << endl;
        return false;
    }
}

bool Searcher::loadDocumentStore(const std::string& filename) {
    try {
        ifstream file(filename, ios::binary);
        if (!file) {
            cerr << "Файл не найден: " << filename << endl;
            return false;
        }
        
        uint32_t doc_count;
        file.read(reinterpret_cast<char*>(&doc_count), sizeof(doc_count));
        
        cout << "📄 Загрузка " << doc_count << " документов..." << endl;
        
        for (uint32_t i = 0; i < doc_count; ++i) {
            uint32_t doc_id;
            file.read(reinterpret_cast<char*>(&doc_id), sizeof(doc_id));
            
            // Читаем URL
            uint32_t url_len;
            file.read(reinterpret_cast<char*>(&url_len), sizeof(url_len));
            string url(url_len, '\0');
            file.read(&url[0], url_len);
            
            // Читаем заголовок
            uint32_t title_len;
            file.read(reinterpret_cast<char*>(&title_len), sizeof(title_len));
            string title(title_len, '\0');
            file.read(&title[0], title_len);
            
            // Читаем метаданные
            uint32_t token_count;
            uint64_t timestamp;
            file.read(reinterpret_cast<char*>(&token_count), sizeof(token_count));
            file.read(reinterpret_cast<char*>(&timestamp), sizeof(timestamp));
            
            // Сохраняем документ
            doc_urls_[doc_id] = url;
            doc_titles_[doc_id] = title;
            
            if (i % 100 == 0) {
                cout << "   Загружено " << i << "/" << doc_count << " документов" << endl;
            }
        }
        
        cout << "✅ Документы загружены" << endl;
        return true;
        
    } catch (const exception& e) {
        cerr << "Ошибка чтения документов: " << e.what() << endl;
        return false;
    }
}

bool Searcher::loadInvertedIndex(const std::string& header_file, 
                                 const std::string& data_file) {
    try {
        ifstream header_stream(header_file, ios::binary);
        if (!header_stream) {
            cerr << "Файл не найден: " << header_file << endl;
            return false;
        }
        
        // Открываем файл с данными
        ifstream data_stream(data_file, ios::binary);
        if (!data_stream) {
            cerr << "Файл не найден: " << data_file << endl;
            return false;
        }
        
        // Читаем заголовки постингов
        storage::PostingListHeader posting_header;
        
        cout << "🔠 Загрузка обратного индекса..." << endl;
        
        while (header_stream.read(reinterpret_cast<char*>(&posting_header), 
                                 sizeof(posting_header))) {
            
            if (posting_header.term_id == 0) break;
            
            // Перемещаемся к данным постинга
            data_stream.seekg(posting_header.list_offset);
            
            // Читаем сжатые данные
            vector<uint8_t> compressed_data(posting_header.list_size);
            data_stream.read(reinterpret_cast<char*>(compressed_data.data()), 
                           posting_header.list_size);
            
            // Декодируем постинговый список
            storage::CompressedPostingList compressed_list;
            compressed_list.data = compressed_data;
            vector<uint32_t> postings = compressed_list.decode();
            
            // Сохраняем в памяти
            // Пока сохраняем как term_id -> postings, позже добавим mapping к терминам
            inverted_index_by_id_[posting_header.term_id] = postings;
        }
        
        cout << "✅ Обратный индекс загружен" << endl;
        return true;
        
    } catch (const exception& e) {
        cerr << "Ошибка чтения обратного индекса: " << e.what() << endl;
        return false;
    }
}

bool Searcher::loadTermDictionary(const std::string& filename) {
    try {
        ifstream file(filename, ios::binary);
        if (!file) {
            cerr << "Файл словаря не найден: " << filename << endl;
            // Это не критическая ошибка, продолжаем
            return true;
        }
        
        uint32_t term_count;
        file.read(reinterpret_cast<char*>(&term_count), sizeof(term_count));
        
        for (uint32_t i = 0; i < term_count; ++i) {
            uint32_t term_id;
            file.read(reinterpret_cast<char*>(&term_id), sizeof(term_id));
            
            uint32_t term_len;
            file.read(reinterpret_cast<char*>(&term_len), sizeof(term_len));
            
            string term(term_len, '\0');
            file.read(&term[0], term_len);
            
            term_id_to_string_[term_id] = term;
            term_string_to_id_[term] = term_id;
        }
        
        cout << "📚 Загружено " << term_count << " терминов" << endl;
        return true;
        
    } catch (const exception& e) {
        cerr << "Ошибка чтения словаря терминов: " << e.what() << endl;
        return false;
    }
}

vector<SearchResult> Searcher::search(const std::string& query, 
                                     size_t limit, size_t offset) {
    clock_t start_time = clock();
    
    // Проверяем кэш
    string cache_key = query + "_" + to_string(limit) + "_" + to_string(offset);
    auto cache_it = query_cache_.find(cache_key);
    
    if (cache_it != query_cache_.end()) {
        auto& cached = cache_it->second;
        // Проверяем не устарел ли кэш (5 минут)
        time_t now = time(nullptr);
        
        if (now - (time_t)cached.timestamp < 300) {
            // Возвращаем из кэша
            return getResultsFromCache(cached.results, offset, limit);
        }
    }
    
    // Выполняем запрос
    vector<uint32_t> doc_ids = executeQuery(query);
    
    // Сортируем по ID (в реальной реализации - по релевантности)
    sort(doc_ids.begin(), doc_ids.end());
    
    // Формируем результаты
    vector<SearchResult> results;
    
    // Извлекаем термины запроса для сниппетов
    auto query_terms = QueryParser::tokenizeQuery(query);
    unordered_set<string> terms_set(query_terms.begin(), query_terms.end());
    
    size_t end_idx = min(doc_ids.size(), offset + limit);
    for (size_t i = offset; i < end_idx; ++i) {
        uint32_t doc_id = doc_ids[i];
        
        SearchResult result;
        result.doc_id = doc_id;
        
        auto url_it = doc_urls_.find(doc_id);
        auto title_it = doc_titles_.find(doc_id);
        
        if (url_it != doc_urls_.end()) {
            result.url = url_it->second;
        } else {
            result.url = "https://example.com/doc/" + to_string(doc_id);
        }
        
        if (title_it != doc_titles_.end()) {
            result.title = title_it->second;
        } else {
            result.title = "Документ " + to_string(doc_id);
        }
        
        result.snippet = generateSnippet(doc_id, terms_set);
        
        // Простая оценка релевантности
        result.score = 1.0 - (static_cast<double>(i) / doc_ids.size() * 0.3);
        
        results.push_back(result);
    }
    
    // Сортируем по убыванию релевантности
    sort(results.begin(), results.end());
    
    // Сохраняем в кэш
    time_t now_sec = time(nullptr);
    
    CachedQuery cached;
    cached.results = doc_ids;
    cached.timestamp = static_cast<uint64_t>(now_sec);
    query_cache_[cache_key] = cached;
    
    // Обновляем статистику
    double query_time = (double)(clock() - start_time) * 1000.0 / CLOCKS_PER_SEC;
    updateStats(query_time);
    
    return results;
}

vector<SearchResult> Searcher::getResultsFromCache(const vector<uint32_t>& doc_ids,
                                                  size_t offset, size_t limit) {
    vector<SearchResult> results;
    
    size_t end_idx = min(doc_ids.size(), offset + limit);
    for (size_t i = offset; i < end_idx; ++i) {
        uint32_t doc_id = doc_ids[i];
        
        SearchResult result;
        result.doc_id = doc_id;
        
        auto url_it = doc_urls_.find(doc_id);
        auto title_it = doc_titles_.find(doc_id);
        
        if (url_it != doc_urls_.end()) {
            result.url = url_it->second;
        }
        
        if (title_it != doc_titles_.end()) {
            result.title = title_it->second;
        }
        
        result.score = 1.0;
        results.push_back(result);
    }
    
    return results;
}

bool Searcher::getDocumentInfo(uint32_t doc_id, string& url, 
                              string& title) const {
    auto url_it = doc_urls_.find(doc_id);
    auto title_it = doc_titles_.find(doc_id);
    
    if (url_it != doc_urls_.end() && title_it != doc_titles_.end()) {
        url = url_it->second;
        title = title_it->second;
        return true;
    }
    
    return false;
}

Searcher::SearchStats Searcher::getStats() const {
    SearchStats stats = stats_;
    if (stats.total_queries > 0) {
        stats.avg_query_time = total_query_time_ / stats.total_queries;
    }
    return stats;
}

void Searcher::updateStats(double query_time) {
    stats_.total_queries++;
    total_query_time_ += query_time;
}

// Операции над списками
vector<uint32_t> Searcher::intersectLists(const vector<uint32_t>& list1,
                                         const vector<uint32_t>& list2) {
    vector<uint32_t> result;
    
    if (list1.empty() || list2.empty()) {
        return result;
    }
    
    // Используем два указателя для пересечения отсортированных списков
    size_t i = 0, j = 0;
    
    while (i < list1.size() && j < list2.size()) {
        if (list1[i] == list2[j]) {
            result.push_back(list1[i]);
            i++;
            j++;
        } else if (list1[i] < list2[j]) {
            i++;
        } else {
            j++;
        }
    }
    
    return result;
}

vector<uint32_t> Searcher::unionLists(const vector<uint32_t>& list1,
                                     const vector<uint32_t>& list2) {
    vector<uint32_t> result;
    
    if (list1.empty()) return list2;
    if (list2.empty()) return list1;
    
    // Используем слияние отсортированных списков
    size_t i = 0, j = 0;
    
    while (i < list1.size() && j < list2.size()) {
        if (list1[i] < list2[j]) {
            if (result.empty() || result.back() != list1[i]) {
                result.push_back(list1[i]);
            }
            i++;
        } else if (list1[i] > list2[j]) {
            if (result.empty() || result.back() != list2[j]) {
                result.push_back(list2[j]);
            }
            j++;
        } else {
            if (result.empty() || result.back() != list1[i]) {
                result.push_back(list1[i]);
            }
            i++;
            j++;
        }
    }
    
    // Добавляем остаток
    while (i < list1.size()) {
        if (result.empty() || result.back() != list1[i]) {
            result.push_back(list1[i]);
        }
        i++;
    }
    
    while (j < list2.size()) {
        if (result.empty() || result.back() != list2[j]) {
            result.push_back(list2[j]);
        }
        j++;
    }
    
    return result;
}

vector<uint32_t> Searcher::complementList(const vector<uint32_t>& list,
                                         size_t total_docs) {
    vector<uint32_t> result;
    
    if (total_docs == 0) {
        return result;
    }
    
    // Создаем bitmap присутствия
    vector<bool> present(total_docs + 1, false);
    
    for (uint32_t doc_id : list) {
        if (doc_id <= total_docs) {
            present[doc_id] = true;
        }
    }
    
    // Добавляем отсутствующие документы
    for (uint32_t i = 1; i <= total_docs; ++i) {
        if (!present[i]) {
            result.push_back(i);
        }
    }
    
    return result;
}

// C-интерфейс
extern "C" {
    void* create_searcher() {
        return new Searcher();
    }
    
    void destroy_searcher(void* searcher) {
        if (searcher) {
            delete static_cast<Searcher*>(searcher);
        }
    }
    
    bool searcher_load_index(void* searcher, const char* index_dir) {
        try {
            Searcher* s = static_cast<Searcher*>(searcher);
            if (!s) return false;
            
            return s->loadIndex(index_dir);
        } catch (...) {
            return false;
        }
    }
    
    size_t searcher_search(void* searcher, const char* query,
                          size_t limit, size_t offset,
                          uint32_t* doc_ids, char** urls,
                          char** titles, double* scores) {
        try {
            Searcher* s = static_cast<Searcher*>(searcher);
            if (!s) return 0;
            
            auto results = s->search(query, limit, offset);
            
            size_t count = min(results.size(), limit);
            for (size_t i = 0; i < count; ++i) {
                doc_ids[i] = results[i].doc_id;
                
                // Выделяем память для строк
                urls[i] = new char[results[i].url.size() + 1];
                strcpy(urls[i], results[i].url.c_str());
                
                titles[i] = new char[results[i].title.size() + 1];
                strcpy(titles[i], results[i].title.c_str());
                
                scores[i] = results[i].score;
            }
            
            return count;
            
        } catch (...) {
            return 0;
        }
    }
    
    void searcher_free_results(char** urls, char** titles, size_t count) {
        for (size_t i = 0; i < count; ++i) {
            delete[] urls[i];
            delete[] titles[i];
        }
    }
    
    bool searcher_get_document_info(void* searcher, uint32_t doc_id,
                                   char* url_buffer, size_t url_size,
                                   char* title_buffer, size_t title_size) {
        try {
            Searcher* s = static_cast<Searcher*>(searcher);
            if (!s) return false;
            
            string url, title;
            bool success = s->getDocumentInfo(doc_id, url, title);
            
            if (success) {
                // Копируем в буферы
                strncpy(url_buffer, url.c_str(), url_size - 1);
                url_buffer[url_size - 1] = '\0';
                
                strncpy(title_buffer, title.c_str(), title_size - 1);
                title_buffer[title_size - 1] = '\0';
            }
            
            return success;
            
        } catch (...) {
            return false;
        }
    }
}