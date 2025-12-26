#ifndef TOKENIZER_H
#define TOKENIZER_H

#include <string>
#include <vector>
#include <unordered_set>

class Tokenizer {
public:
    Tokenizer(const std::string& language = "ru");
    ~Tokenizer();
    
    std::vector<std::string> tokenize(const std::string& text, bool remove_stopwords = true);
    std::vector<std::pair<std::string, int>> getFrequency(const std::string& text);
    
    struct TokenStats {
        size_t total_tokens;
        size_t unique_tokens;
        double avg_token_length;
        double lexical_diversity;
        std::vector<std::pair<std::string, int>> most_common;
    };
    
    TokenStats analyzeText(const std::string& text);
    
private:
    bool isStopWord(const std::string& word) const;
    void loadStopWords(const std::string& language);
    std::string cleanWord(const std::string& word) const;
    
    std::unordered_set<std::string> russian_stopwords_;
    std::unordered_set<std::string> english_stopwords_;
    size_t min_token_length_;
    std::string current_language_;
};

#endif // TOKENIZER_H