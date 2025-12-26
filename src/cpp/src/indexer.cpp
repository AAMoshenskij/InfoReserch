#include "indexer.h"
#include "storage.h"
#include <iostream>
#include <fstream>
#include <algorithm>
#include <cstring>
#include <sys/stat.h>  // для mkdir
#include <dirent.h>    // для чтения директорий
#include <cstdlib>

Indexer::Indexer() : next_doc_id_(1), next_term_id_(1) {
    stats_ = {0, 0, 0, 0, 0, 0.0};
}

Indexer::~Indexer() {}

// Вспомогательная функция для создания директорий
bool create_directory_recursive(const std::string& path) {
    size_t pos = 0;
    std::string dir;
    int mdret;
    
    if (path[path.size()-1] != '/') {
        dir = path + "/";
    } else {
        dir = path;
    }
    
    while ((pos = dir.find_first_of('/', pos)) != std::string::npos) {
        std::string subdir = dir.substr(0, pos);
        if (!subdir.empty()) {
            mdret = mkdir(subdir.c_str(), 0777);
            if (mdret != 0 && errno != EEXIST) {
                return false;
            }
        }
        pos++;
    }
    return true;
}

// Вспомогательная функция для получения размера файла
uint64_t get_file_size(const std::string& filename) {
    std::ifstream file(filename, std::ios::binary | std::ios::ate);
    if (!file) return 0;
    return file.tellg();
}

void Indexer::addDocument(uint32_t doc_id, const std::string& url,
                         const std::string& title, const std::vector<std::string>& tokens) {
    // Сохраняем информацию о документе
    DocumentInfo doc_info(doc_id, url, title, static_cast<uint32_t>(tokens.size()));
    doc_info.timestamp = static_cast<uint64_t>(time(nullptr));
    document_store_[doc_id] = doc_info;
    
    // Обрабатываем токены
    for (const auto& token : tokens) {
        processTerm(token, doc_id);
    }
    
    // Обновляем статистику
    stats_.total_documents++;
    stats_.total_tokens += tokens.size();
}

void Indexer::processTerm(const std::string& term, uint32_t doc_id) {
    std::string normalized = term;
    normalizeTerm(normalized);
    
    if (normalized.empty()) return;
    
    // Получаем или создаем ID термина
    uint32_t term_id;
    if (term_ids_.find(normalized) == term_ids_.end()) {
        term_id = next_term_id_++;
        term_ids_[normalized] = term_id;
        id_to_term_[term_id] = normalized;
        stats_.unique_terms++;
    } else {
        term_id = term_ids_[normalized];
    }
    
    // Добавляем в обратный индекс
    inverted_index_[normalized].push_back(doc_id);
    stats_.total_terms++;
}

void Indexer::normalizeTerm(std::string& term) {
    // Приводим к нижнему регистру
    std::transform(term.begin(), term.end(), term.begin(),
                  [](unsigned char c){ return std::tolower(c); });
    
    // Удаляем лишние символы
    term.erase(std::remove_if(term.begin(), term.end(),
                             [](char c) { return !std::isalnum(c) && c != '-'; }),
               term.end());
}

bool Indexer::buildIndex(const std::string& output_dir) {
    try {
        // Сортируем и сжимаем постинговые списки
        sortAndCompressPostings();
        
        // Создаем директорию
        if (!create_directory_recursive(output_dir)) {
            std::cerr << "❌ Не удалось создать директорию: " << output_dir << std::endl;
            return false;
        }
        
        // Сохраняем заголовок
        storage::IndexHeader header;
        const char* magic_str = "SEARCHIDX";
        std::memcpy(header.magic, magic_str, 8);
        header.version = 1;
        header.doc_count = stats_.total_documents;
        header.term_count = stats_.unique_terms;
        header.total_tokens = stats_.total_tokens;
        header.timestamp = static_cast<uint64_t>(time(nullptr));
        header.flags = 0;
        memset(header.reserved, 0, sizeof(header.reserved));
        
        std::string header_file = output_dir + "/index_header.bin";
        std::ofstream header_stream(header_file, std::ios::binary);
        if (!header_stream) {
            std::cerr << "❌ Не удалось открыть файл: " << header_file << std::endl;
            return false;
        }
        header_stream.write(reinterpret_cast<char*>(&header), sizeof(header));
        header_stream.close();
        
        // Сохраняем обратный индекс
        std::string index_file = output_dir + "/inverted_index.bin";
        std::ofstream index_stream(index_file, std::ios::binary);
        if (!index_stream) {
            std::cerr << "❌ Не удалось открыть файл: " << index_file << std::endl;
            return false;
        }
        
        // Сохраняем заголовки постингов
        std::string posting_file = output_dir + "/posting_headers.bin";
        std::ofstream posting_stream(posting_file, std::ios::binary);
        if (!posting_stream) {
            std::cerr << "❌ Не удалось открыть файл: " << posting_file << std::endl;
            return false;
        }
        
        for (const auto& [term, postings] : inverted_index_) {
            uint32_t term_id = term_ids_[term];
            uint32_t doc_count = static_cast<uint32_t>(postings.size());
            
            storage::PostingListHeader posting_header;
            posting_header.term_id = term_id;
            posting_header.doc_count = doc_count;
            posting_header.list_offset = static_cast<uint32_t>(index_stream.tellp());
            
            // Записываем постинги (простой формат)
            for (uint32_t doc_id : postings) {
                index_stream.write(reinterpret_cast<char*>(&doc_id), sizeof(doc_id));
            }
            
            posting_header.list_size = static_cast<uint32_t>(
                index_stream.tellp()) - posting_header.list_offset;
            
            // Сохраняем заголовок постинга
            posting_stream.write(reinterpret_cast<char*>(&posting_header), 
                                sizeof(posting_header));
        }
        
        index_stream.close();
        posting_stream.close();
        
        // Сохраняем информацию о документах
        saveDocumentStore(output_dir + "/document_store.bin");
        
        // Обновляем статистику размера
        stats_.index_size_bytes = 0;
        stats_.index_size_bytes += get_file_size(header_file);
        stats_.index_size_bytes += get_file_size(index_file);
        stats_.index_size_bytes += get_file_size(posting_file);
        stats_.index_size_bytes += get_file_size(output_dir + "/document_store.bin");
        
        if (stats_.total_documents > 0) {
            stats_.avg_doc_length = static_cast<double>(stats_.total_tokens) / 
                                   stats_.total_documents;
        }
        
        std::cout << "✅ Индекс построен успешно" << std::endl;
        std::cout << "   Документов: " << stats_.total_documents << std::endl;
        std::cout << "   Уникальных терминов: " << stats_.unique_terms << std::endl;
        std::cout << "   Всего токенов: " << stats_.total_tokens << std::endl;
        std::cout << "   Размер индекса: " << stats_.index_size_bytes / 1024 << " KB" << std::endl;
        
        return true;
        
    } catch (const std::exception& e) {
        std::cerr << "❌ Ошибка построения индекса: " << e.what() << std::endl;
        return false;
    }
}

void Indexer::sortAndCompressPostings() {
    for (auto& [term, postings] : inverted_index_) {
        // Сортируем и удаляем дубликаты
        std::sort(postings.begin(), postings.end());
        postings.erase(std::unique(postings.begin(), postings.end()), postings.end());
    }
}

bool Indexer::saveDocumentStore(const std::string& filename) const {
    try {
        std::ofstream file(filename, std::ios::binary);
        if (!file) {
            std::cerr << "❌ Не удалось открыть файл: " << filename << std::endl;
            return false;
        }
        
        // Простой заголовок
        uint32_t doc_count = static_cast<uint32_t>(document_store_.size());
        file.write(reinterpret_cast<const char*>(&doc_count), sizeof(doc_count));
        
        for (const auto& [doc_id, doc_info] : document_store_) {
            file.write(reinterpret_cast<const char*>(&doc_id), sizeof(doc_id));
            
            // Сохраняем URL
            uint32_t url_len = static_cast<uint32_t>(doc_info.url.size());
            file.write(reinterpret_cast<const char*>(&url_len), sizeof(url_len));
            file.write(doc_info.url.c_str(), url_len);
            
            // Сохраняем заголовок
            uint32_t title_len = static_cast<uint32_t>(doc_info.title.size());
            file.write(reinterpret_cast<const char*>(&title_len), sizeof(title_len));
            file.write(doc_info.title.c_str(), title_len);
            
            // Сохраняем метаданные
            file.write(reinterpret_cast<const char*>(&doc_info.token_count), 
                      sizeof(doc_info.token_count));
            file.write(reinterpret_cast<const char*>(&doc_info.timestamp), 
                      sizeof(doc_info.timestamp));
        }
        
        return true;
        
    } catch (const std::exception& e) {
        std::cerr << "❌ Ошибка сохранения документов: " << e.what() << std::endl;
        return false;
    }
}

Indexer::IndexStats Indexer::getStats() const {
    return stats_;
}

// C-интерфейс для Python
extern "C" {
    void* create_indexer() {
        return new Indexer();
    }
    
    void destroy_indexer(void* indexer) {
        if (indexer) {
            delete static_cast<Indexer*>(indexer);
        }
    }
    
    bool indexer_add_document(void* indexer, uint32_t doc_id,
                             const char* url, const char* title,
                             const char** tokens, size_t token_count) {
        try {
            Indexer* idx = static_cast<Indexer*>(indexer);
            if (!idx) return false;
            
            std::vector<std::string> token_vec;
            
            for (size_t i = 0; i < token_count; ++i) {
                token_vec.push_back(tokens[i]);
            }
            
            idx->addDocument(doc_id, url, title, token_vec);
            return true;
        } catch (...) {
            return false;
        }
    }
    
    bool indexer_build_index(void* indexer, const char* output_dir) {
        try {
            Indexer* idx = static_cast<Indexer*>(indexer);
            if (!idx) return false;
            
            return idx->buildIndex(output_dir);
        } catch (...) {
            return false;
        }
    }
    
    void* indexer_get_stats(void* indexer) {
        try {
            Indexer* idx = static_cast<Indexer*>(indexer);
            if (!idx) return nullptr;
            
            Indexer::IndexStats* stats = new Indexer::IndexStats(idx->getStats());
            return stats;
        } catch (...) {
            return nullptr;
        }
    }
    
    void free_stats(void* stats) {
        if (stats) {
            delete static_cast<Indexer::IndexStats*>(stats);
        }
    }
}