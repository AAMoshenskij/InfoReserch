#ifndef SEARCHER_H
#define SEARCHER_H

#include <string>
#include <vector>
#include <unordered_map>
#include <memory>
#include <cstdint>
#include "query_parser.h"

struct SearchResult {
    uint32_t doc_id;
    std::string url;
    std::string title;
    std::string snippet;
    double score;
    
    SearchResult(uint32_t id = 0, const std::string& url = "", 
                const std::string& title = "", double score = 0.0)
        : doc_id(id), url(url), title(title), score(score) {}
    
    bool operator<(const SearchResult& other) const {
        return score > other.score; // Сортировка по убыванию релевантности
    }
};

class Searcher {
public:
    Searcher();
    ~Searcher();
    
    // Инициализация
    bool loadIndex(const std::string& index_dir);
    
    // Поиск
    std::vector<SearchResult> search(const std::string& query, 
                                    size_t limit = 50, 
                                    size_t offset = 0);
    
    // Прямой доступ к документу
    bool getDocumentInfo(uint32_t doc_id, std::string& url, 
                        std::string& title) const;
    
    // Статистика
    struct SearchStats {
        size_t total_documents;
        size_t unique_terms;
        double avg_query_time;
        size_t total_queries;
    };
    
    SearchStats getStats() const;
    
private:
    // Индексы
    std::unordered_map<std::string, std::vector<uint32_t>> inverted_index_;
    std::unordered_map<uint32_t, std::string> doc_urls_;
    std::unordered_map<uint32_t, std::string> doc_titles_;
    bool loadDocumentStore(const std::string& filename);
    bool loadInvertedIndex(const std::string& header_file, 
                          const std::string& index_file);
    bool loadIndexHeader(const std::string& filename);
    
    // Парсер запросов
    QueryParser parser_;
    
    // Кэш запросов
    struct CachedQuery {
        std::vector<uint32_t> results;
        uint64_t timestamp;
    };
    
    std::unordered_map<std::string, CachedQuery> query_cache_;
    
    // Статистика
    SearchStats stats_;
    double total_query_time_;
    
    // Вспомогательные методы
    void createTestIndex();  // Добавьте эту декларацию
    std::vector<uint32_t> executeQuery(const std::string& query);
    std::string generateSnippet(uint32_t doc_id, 
                               const std::unordered_set<std::string>& query_terms);
    void updateStats(double query_time);  // Измените на double
    
    // Операции над постинговыми списками
    std::vector<uint32_t> intersectLists(const std::vector<uint32_t>& list1,
                                        const std::vector<uint32_t>& list2);
    std::vector<uint32_t> unionLists(const std::vector<uint32_t>& list1,
                                    const std::vector<uint32_t>& list2);
    std::vector<uint32_t> complementList(const std::vector<uint32_t>& list,
                                        size_t total_docs);
};

#endif // SEARCHER_H