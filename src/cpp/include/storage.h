#ifndef STORAGE_H
#define STORAGE_H

#include <cstdint>
#include <vector>
#include <string>

// Форматы бинарных файлов
namespace storage {

// Заголовок индексного файла
struct IndexHeader {
    char magic[8];           // "SEARCHIDX"
    uint32_t version;        // Версия формата
    uint32_t doc_count;      // Количество документов
    uint32_t term_count;     // Количество уникальных терминов
    uint64_t total_tokens;   // Общее количество токенов
    uint64_t timestamp;      // Время создания
    uint32_t flags;          // Флаги (сжатие, стемминг и т.д.)
    uint32_t reserved[4];    // Зарезервировано
};

// Запись постингового списка
struct PostingListHeader {
    uint32_t term_id;        // ID термина
    uint32_t doc_count;      // Количество документов в списке
    uint32_t list_offset;    // Смещение до списка
    uint32_t list_size;      // Размер списка в байтах
};

// Сжатый постинговый список (varbyte encoding)
struct CompressedPostingList {
    std::vector<uint8_t> data;
    
    void addDocument(uint32_t doc_id);
    std::vector<uint32_t> decode() const;
    size_t size() const { return data.size(); }
};

// Хранение информации о документах
struct DocumentStoreHeader {
    uint32_t doc_count;
    uint32_t total_size;
    uint64_t checksum;
};

// Утилиты для работы с бинарными данными
class BinaryWriter {
public:
    BinaryWriter(const std::string& filename);
    ~BinaryWriter();
    
    bool writeUInt32(uint32_t value);
    bool writeUInt64(uint64_t value);
    bool writeString(const std::string& str);
    bool writeBytes(const uint8_t* data, size_t size);
    
private:
    FILE* file_;
};

class BinaryReader {
public:
    BinaryReader(const std::string& filename);
    ~BinaryReader();
    
    bool readUInt32(uint32_t& value);
    bool readUInt64(uint64_t& value);
    bool readString(std::string& str, size_t length);
    bool readBytes(uint8_t* buffer, size_t size);
    bool seek(size_t offset);
    
private:
    FILE* file_;
};

} // namespace storage

#endif // STORAGE_H