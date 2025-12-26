#include "tokenizer.h"
#include <algorithm>
#include <cctype>
#include <sstream>
#include <regex>
#include <fstream>

Tokenizer::Tokenizer(const std::string& language) 
    : min_token_length_(2), current_language_(language) {
    loadStopWords(language);
}

Tokenizer::~Tokenizer() {}

void Tokenizer::loadStopWords(const std::string& language) {
    russian_stopwords_.clear();
    english_stopwords_.clear();
    
    if (language == "ru" || language == "both") {
        std::vector<std::string> ru_stopwords = {
            "и", "в", "во", "не", "что", "он", "на", "я", "с", "со", "как", "а",
            "то", "все", "она", "так", "его", "но", "да", "ты", "к", "у", "же",
            "вы", "за", "бы", "по", "только", "ее", "мне", "было", "вот", "от",
            "меня", "еще", "нет", "о", "из", "ему", "теперь", "когда", "даже",
            "ну", "ли", "если", "уже", "или", "ни", "быть", "был", "него", "до",
            "вас", "нибудь", "опять", "уж", "вам", "ведь", "там", "потом", "себя",
            "ничего", "ей", "может", "они", "тут", "где", "есть", "надо", "ней",
            "для", "мы", "тебя", "их", "чем", "была", "сам", "чтоб", "без", "будто",
            "чего", "раз", "тоже", "себе", "под", "будет", "ж", "тогда", "кто",
            "этот", "того", "потому", "этого", "какой", "совсем", "ним", "здесь",
            "этом", "один", "почти", "мой", "тем", "чтобы", "нее", "сейчас", "были",
            "куда", "зачем", "всех", "никогда", "можно", "при", "наконец", "два",
            "об", "другой", "хоть", "после", "над", "больше", "тот", "через", "эти",
            "нас", "про", "всего", "них", "какая", "много", "разве", "три", "эту",
            "моя", "впрочем", "хорошо", "свою", "этой", "перед", "иногда", "лучше",
            "чуть", "том", "нельзя", "такой", "им", "более", "всегда", "конечно",
            "всю", "между"
        };
        
        for (const auto& word : ru_stopwords) {
            russian_stopwords_.insert(word);
        }
    }
    
    if (language == "en" || language == "both") {
        std::vector<std::string> en_stopwords = {
            "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
            "of", "with", "by", "about", "against", "between", "into", "through",
            "during", "before", "after", "above", "below", "from", "up", "down",
            "out", "off", "over", "under", "again", "further", "then", "once",
            "here", "there", "when", "where", "why", "how", "all", "any", "both",
            "each", "few", "more", "most", "other", "some", "such", "no", "nor",
            "not", "only", "own", "same", "so", "than", "too", "very", "s", "t",
            "can", "will", "just", "don", "should", "now"
        };
        
        for (const auto& word : en_stopwords) {
            english_stopwords_.insert(word);
        }
    }
}

bool Tokenizer::isStopWord(const std::string& word) const {
    if (current_language_ == "ru" || current_language_ == "both") {
        if (russian_stopwords_.find(word) != russian_stopwords_.end()) {
            return true;
        }
    }
    
    if (current_language_ == "en" || current_language_ == "both") {
        if (english_stopwords_.find(word) != english_stopwords_.end()) {
            return true;
        }
    }
    
    return false;
}

std::string Tokenizer::cleanWord(const std::string& word) const {
    std::string result;
    for (char c : word) {
        if (std::isalnum(c) || c == '-' || c == '_') {
            result += std::tolower(c);
        }
    }
    return result;
}

std::vector<std::string> Tokenizer::tokenize(const std::string& text, bool remove_stopwords) {
    std::vector<std::string> tokens;
    
    if (text.empty()) {
        return tokens;
    }
    
    // Используем более простое разбиение на слова
    std::string current_token;
    for (char c : text) {
        if (std::isalnum(static_cast<unsigned char>(c)) || c == '-' || c == '_') {
            current_token += std::tolower(c);
        } else if (!current_token.empty()) {
            // Проверяем минимальную длину
            if (current_token.length() >= min_token_length_) {
                // Убираем чисто числовые токены
                if (!std::all_of(current_token.begin(), current_token.end(), ::isdigit)) {
                    // Убираем стоп-слова если нужно
                    if (!remove_stopwords || !isStopWord(current_token)) {
                        tokens.push_back(current_token);
                    }
                }
            }
            current_token.clear();
        }
    }
    
    // Добавляем последний токен если есть
    if (!current_token.empty() && current_token.length() >= min_token_length_) {
        if (!std::all_of(current_token.begin(), current_token.end(), ::isdigit)) {
            if (!remove_stopwords || !isStopWord(current_token)) {
                tokens.push_back(current_token);
            }
        }
    }
    
    return tokens;
}

std::vector<std::pair<std::string, int>> Tokenizer::getFrequency(const std::string& text) {
    auto tokens = tokenize(text, false);
    std::unordered_map<std::string, int> freq_map;
    
    for (const auto& token : tokens) {
        freq_map[token]++;
    }
    
    std::vector<std::pair<std::string, int>> result;
    for (const auto& [token, freq] : freq_map) {
        result.emplace_back(token, freq);
    }
    
    std::sort(result.begin(), result.end(),
             [](const auto& a, const auto& b) { return a.second > b.second; });
    
    return result;
}

Tokenizer::TokenStats Tokenizer::analyzeText(const std::string& text) {
    auto tokens = tokenize(text, false);
    TokenStats stats;
    
    stats.total_tokens = tokens.size();
    
    std::unordered_set<std::string> unique_tokens;
    double total_length = 0;
    std::unordered_map<std::string, int> freq_map;
    
    for (const auto& token : tokens) {
        unique_tokens.insert(token);
        total_length += token.length();
        freq_map[token]++;
    }
    
    stats.unique_tokens = unique_tokens.size();
    stats.avg_token_length = stats.total_tokens > 0 ? total_length / stats.total_tokens : 0;
    stats.lexical_diversity = stats.total_tokens > 0 ? 
        static_cast<double>(stats.unique_tokens) / stats.total_tokens : 0;
    
    std::vector<std::pair<std::string, int>> freq_vec(freq_map.begin(), freq_map.end());
    std::sort(freq_vec.begin(), freq_vec.end(),
             [](const auto& a, const auto& b) { return a.second > b.second; });
    
    size_t limit = std::min(freq_vec.size(), static_cast<size_t>(20));
    stats.most_common.assign(freq_vec.begin(), freq_vec.begin() + limit);
    
    return stats;
}