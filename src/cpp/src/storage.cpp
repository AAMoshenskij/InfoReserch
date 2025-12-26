#include "storage.h"
#include <cstring>
#include <stdexcept>

namespace storage {

BinaryWriter::BinaryWriter(const std::string& filename) {
    file_ = fopen(filename.c_str(), "wb");
    if (!file_) {
        throw std::runtime_error("Cannot open file for writing: " + filename);
    }
}

BinaryWriter::~BinaryWriter() {
    if (file_) {
        fclose(file_);
    }
}

bool BinaryWriter::writeUInt32(uint32_t value) {
    return fwrite(&value, sizeof(value), 1, file_) == 1;
}

bool BinaryWriter::writeUInt64(uint64_t value) {
    return fwrite(&value, sizeof(value), 1, file_) == 1;
}

bool BinaryWriter::writeString(const std::string& str) {
    uint32_t length = static_cast<uint32_t>(str.size());
    if (!writeUInt32(length)) return false;
    return fwrite(str.c_str(), 1, length, file_) == length;
}

bool BinaryWriter::writeBytes(const uint8_t* data, size_t size) {
    return fwrite(data, 1, size, file_) == size;
}

BinaryReader::BinaryReader(const std::string& filename) {
    file_ = fopen(filename.c_str(), "rb");
    if (!file_) {
        throw std::runtime_error("Cannot open file for reading: " + filename);
    }
}

BinaryReader::~BinaryReader() {
    if (file_) {
        fclose(file_);
    }
}

bool BinaryReader::readUInt32(uint32_t& value) {
    return fread(&value, sizeof(value), 1, file_) == 1;
}

bool BinaryReader::readUInt64(uint64_t& value) {
    return fread(&value, sizeof(value), 1, file_) == 1;
}

bool BinaryReader::readString(std::string& str, size_t length) {
    str.resize(length);
    return fread(&str[0], 1, length, file_) == length;
}

bool BinaryReader::readBytes(uint8_t* buffer, size_t size) {
    return fread(buffer, 1, size, file_) == size;
}

bool BinaryReader::seek(size_t offset) {
    return fseek(file_, static_cast<long>(offset), SEEK_SET) == 0;
}

// CompressedPostingList методы
void CompressedPostingList::addDocument(uint32_t doc_id) {
    // Простая вариативная кодировка (varbyte)
    while (doc_id >= 0x80) {
        data.push_back(static_cast<uint8_t>((doc_id & 0x7F) | 0x80));
        doc_id >>= 7;
    }
    data.push_back(static_cast<uint8_t>(doc_id & 0x7F));
}

std::vector<uint32_t> CompressedPostingList::decode() const {
    std::vector<uint32_t> result;
    uint32_t doc_id = 0;
    int shift = 0;
    
    for (uint8_t byte : data) {
        doc_id |= static_cast<uint32_t>(byte & 0x7F) << shift;
        shift += 7;
        
        if ((byte & 0x80) == 0) {
            result.push_back(doc_id);
            doc_id = 0;
            shift = 0;
        }
    }
    
    return result;
}

} // namespace storage