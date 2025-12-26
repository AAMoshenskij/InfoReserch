#include <cstring>
#include <vector>
#include <string>
#include <algorithm>
#include <unordered_map>
#include <map>
#include <cmath>
#include <cctype>
#include <iostream>
#include <locale>
#include <codecvt>


extern "C" char** tokenize_text(const char* text, int* count) {
    if (!text || !count) {
        *count = 0;
        return nullptr;
    }
    
    try {
        // Используем wstring для работы с Unicode
        std::wstring_convert<std::codecvt_utf8_utf16<wchar_t>> converter;
        std::wstring wide_text = converter.from_bytes(text);
        
        std::vector<std::wstring> tokens;
        std::wstring current_token;
        
        for (wchar_t c : wide_text) {
            // Проверяем, является ли символ буквой или цифрой
            bool is_letter = std::iswalpha(c);
            bool is_digit = std::iswdigit(c);
            bool is_hyphen = (c == L'-' || c == L'_');
            
            if (is_letter || is_digit || is_hyphen) {
                current_token += std::towlower(c);
            } else if (!current_token.empty()) {
                // Проверяем минимальную длину и что не все цифры
                if (current_token.length() >= 2) {
                    bool all_digits = true;
                    for (wchar_t tc : current_token) {
                        if (!std::iswdigit(tc)) {
                            all_digits = false;
                            break;
                        }
                    }
                    if (!all_digits) {
                        tokens.push_back(current_token);
                    }
                }
                current_token.clear();
            }
        }
        
        // Добавляем последний токен
        if (!current_token.empty() && current_token.length() >= 2) {
            bool all_digits = true;
            for (wchar_t tc : current_token) {
                if (!std::iswdigit(tc)) {
                    all_digits = false;
                    break;
                }
            }
            if (!all_digits) {
                tokens.push_back(current_token);
            }
        }
        
        if (tokens.empty()) {
            *count = 0;
            return nullptr;
        }
        
        // Конвертируем wstring обратно в UTF-8
        std::vector<std::string> utf8_tokens;
        for (const auto& wtoken : tokens) {
            std::wstring_convert<std::codecvt_utf8_utf16<wchar_t>> conv;
            utf8_tokens.push_back(conv.to_bytes(wtoken));
        }
        
        // Выделяем память
        char** result = new char*[utf8_tokens.size()];
        for (size_t i = 0; i < utf8_tokens.size(); ++i) {
            result[i] = new char[utf8_tokens[i].size() + 1];
            std::strcpy(result[i], utf8_tokens[i].c_str());
        }
        
        *count = utf8_tokens.size();
        return result;
        
    } catch (...) {
        *count = 0;
        return nullptr;
    }
}


extern "C" char* stem_word(const char* word) {
    if (!word || strlen(word) == 0) {
        char* empty = new char[1];
        empty[0] = '\0';
        return empty;
    }
    
    try {
        std::wstring_convert<std::codecvt_utf8_utf16<wchar_t>> converter;
        std::wstring wword = converter.from_bytes(word);
        
        // Приводим к нижнему регистру
        std::transform(wword.begin(), wword.end(), wword.begin(), 
                      [](wchar_t c){ return std::towlower(c); });
        
        // Если слово слишком короткое
        if (wword.length() <= 2) {
            std::string result_str = converter.to_bytes(wword);
            char* result = new char[result_str.length() + 1];
            std::strcpy(result, result_str.c_str());
            return result;
        }
        
        // Русские окончания
        std::vector<std::wstring> endings = {
            L"ующийся", L"ющийся", L"ющаяся", 
            L"ющий", L"ющая", L"емый", L"ение",
            L"ать", L"ять", L"ить", L"ость",
            L"ите", L"ишь", L"ый", L"ий",
            L"ой", L"ая", L"яя", L"ое",
            L"ее", L"ом", L"ем", L"им",
            L"ым", L"ах", L"ях", L"ых",
            L"их", L"а", L"я", L"о",
            L"е", L"и", L"ы", L"у",
            L"ю", L"ь"
        };
        
        // Сортируем по длине (самые длинные сначала)
        std::sort(endings.begin(), endings.end(), 
                 [](const std::wstring& a, const std::wstring& b) {
                     return a.length() > b.length();
                 });
        
        // Удаляем окончания
        for (const auto& ending : endings) {
            if (wword.length() > ending.length() + 2) {
                if (wword.length() >= ending.length() && 
                    wword.compare(wword.length() - ending.length(), ending.length(), ending) == 0) {
                    wword = wword.substr(0, wword.length() - ending.length());
                    break;
                }
            }
        }
        
        // Конвертируем обратно в UTF-8
        std::string result_str = converter.to_bytes(wword);
        char* result = new char[result_str.length() + 1];
        std::strcpy(result, result_str.c_str());
        return result;
        
    } catch (...) {
        // В случае ошибки возвращаем исходное слово
        char* result = new char[strlen(word) + 1];
        std::strcpy(result, word);
        return result;
    }
}


extern "C" char* analyze_zipf(const char** tokens, int count) {
    if (!tokens || count <= 0) {
        char* empty_json = new char[3];
        std::strcpy(empty_json, "{}");
        return empty_json;
    }
    
    try {
        std::unordered_map<std::string, int> freq;
        
        // Собираем частоты (с проверкой NULL)
        for (int i = 0; i < count; ++i) {
            if (tokens[i]) {
                freq[std::string(tokens[i])]++;
            }
        }
        
        // Сортируем
        std::vector<std::pair<std::string, int>> sorted(freq.begin(), freq.end());
        std::sort(sorted.begin(), sorted.end(),
            [](const auto& a, const auto& b) { return a.second > b.second; });
        
        // Создаем JSON
        std::string json_str = "{";
        json_str += "\"total_terms\":" + std::to_string(count) + ",";
        json_str += "\"unique_terms\":" + std::to_string(sorted.size()) + ",";
        
        double k = sorted.empty() ? 0 : sorted[0].second;
        json_str += "\"k_estimate\":" + std::to_string(k) + ",";
        json_str += "\"top_terms\":[";
        
        size_t limit = std::min(sorted.size(), size_t(20));
        for (size_t i = 0; i < limit; ++i) {
            // Экранируем JSON символы
            std::string term = sorted[i].first;
            std::string escaped;
            for (char c : term) {
                if (c == '"') escaped += "\\\"";
                else if (c == '\\') escaped += "\\\\";
                else if (c == '\n') escaped += "\\n";
                else if (c == '\r') escaped += "\\r";
                else if (c == '\t') escaped += "\\t";
                else escaped += c;
            }
            
            json_str += "{\"term\":\"" + escaped + "\",\"freq\":" + 
                       std::to_string(sorted[i].second) + "}";
            if (i < limit - 1) json_str += ",";
        }
        json_str += "]}";
        
        char* result = new char[json_str.length() + 1];
        std::strcpy(result, json_str.c_str());
        return result;
        
    } catch (...) {
        char* error_json = new char[50];
        std::strcpy(error_json, "{\"error\":\"analysis_failed\"}");
        return error_json;
    }
}

extern "C" void free_tokens(char** tokens, int count) {
    if (!tokens) return;
    
    for (int i = 0; i < count; ++i) {
        if (tokens[i]) {
            delete[] tokens[i];
        }
    }
    delete[] tokens;
}

extern "C" void free_string(char* str) {
    if (str) {
        delete[] str;
    }
}