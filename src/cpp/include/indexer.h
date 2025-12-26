#ifndef INDEXER_H
#define INDEXER_H

#include <string>
#include <vector>
#include <unordered_map>
#include <unordered_set>
#include <cstdint>
#include "storage.h"

struct DocumentInfo {
    uint32_t doc_id;
    std::string url;
    std::string title;
    uint32_t token_count;
    uint64_t timestamp;
    
    DocumentInfo(uint32_t id = 0, const std::string& url = "", 
                const std::string& title = "", uint32_t count = 0)
        : doc_id(id), url(url), title(title), token_count(count), 
          timestamp(0) {}
};

class Indexer {
public:
    Indexer();
    ~Indexer();
    
    // Основные методы индексации
    void addDocument(uint32_t doc_id, const std::string& url,
                    const std::string& title, const std::vector<std::string>& tokens);
    
    bool buildIndex(const std::string& output_dir);
    bool loadIndex(const std::string& input_dir);
    
    // Статистика
    struct IndexStats {
        uint32_t total_documents;
        uint32_t total_terms;
        uint64_t total_tokens;
        uint32_t unique_terms;
        size_t index_size_bytes;
        double avg_doc_length;
    };
    
    IndexStats getStats() const;
    
    // Сохранение/загрузка
    bool saveDocumentStore(const std::string& filename) const;
    bool loadDocumentStore(const std::string& filename);
    
private:
    // Структуры данных
    std::unordered_map<std::string, std::vector<uint32_t>> inverted_index_;
    std::unordered_map<uint32_t, DocumentInfo> document_store_;
    std::unordered_map<std::string, uint32_t> term_ids_;
    std::unordered_map<uint32_t, std::string> id_to_term_;
    
    uint32_t next_doc_id_;
    uint32_t next_term_id_;
    
    // Вспомогательные методы
    void processTerm(const std::string& term, uint32_t doc_id);
    void sortAndCompressPostings();
    void normalizeTerm(std::string& term);
    
    // Статистика
    IndexStats stats_;
};

#endif // INDEXER_H