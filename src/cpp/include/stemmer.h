#ifndef STEMMER_H
#define STEMMER_H

#include <string>
#include <vector>
#include <unordered_map>

class RussianStemmer {
public:
    RussianStemmer();
    ~RussianStemmer();
    
    std::string stem(const std::string& word);
    std::vector<std::string> stemWords(const std::vector<std::string>& words);
    
    // Для анализа результатов
    struct StemAnalysis {
        size_t original_unique;
        size_t stemmed_unique;
        double reduction_percent;
        std::unordered_map<std::string, std::vector<std::string>> stem_groups;
    };
    
    StemAnalysis analyze(const std::vector<std::string>& words);
    
private:
    bool isVowel(char c) const;
    bool endsWith(const std::string& word, const std::string& suffix) const;
    std::string normalizeWord(const std::string& word) const;
};

#endif // STEMMER_H