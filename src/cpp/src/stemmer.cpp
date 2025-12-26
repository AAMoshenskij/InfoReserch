#include "stemmer.h"
#include <algorithm>
#include <cstring>
#include <sstream>
#include <iostream>
#include <locale>

RussianStemmer::RussianStemmer() {}

RussianStemmer::~RussianStemmer() {}

bool RussianStemmer::isVowel(char c) const {
    c = std::tolower(c);
    static const std::string vowels = "аеёиоуыэюяaeiouy";
    return vowels.find(c) != std::string::npos;
}

bool RussianStemmer::endsWith(const std::string& word, const std::string& suffix) const {
    if (suffix.length() > word.length()) {
        return false;
    }
    return std::equal(suffix.rbegin(), suffix.rend(), word.rbegin());
}

std::string RussianStemmer::normalizeWord(const std::string& word) const {
    std::string result;
    for (char c : word) {
        if (!std::ispunct(static_cast<unsigned char>(c)) && 
            !std::isspace(static_cast<unsigned char>(c))) {
            result += std::tolower(c);
        }
    }
    return result;
}

std::string RussianStemmer::stem(const std::string& word) {
    if (word.length() < 2) {
        return word;
    }
    
    std::string result = word;
    std::transform(result.begin(), result.end(), result.begin(),
                  [](unsigned char c){ return std::tolower(c); });
    
    std::vector<std::pair<std::string, std::string>> endings = {
        {"ующийся", ""}, {"ющийся", ""}, {"ющаяся", ""},
        {"ющий", ""}, {"ющая", ""}, {"емый", ""}, {"ение", ""},
        {"ать", ""}, {"ять", ""}, {"ить", ""}, {"ость", ""},
        {"ите", ""}, {"ишь", ""}, {"ый", ""}, {"ий", ""},
        {"ой", ""}, {"ая", ""}, {"яя", ""}, {"ое", ""},
        {"ее", ""}, {"ие", ""}, {"ом", ""}, {"ем", ""},
        {"им", ""}, {"ым", ""}, {"ах", ""}, {"ях", ""},
        {"ых", ""}, {"их", ""}, {"а", ""}, {"я", ""},
        {"о", ""}, {"е", ""}, {"и", ""}, {"ы", ""},
        {"у", ""}, {"ю", ""}, {"ь", ""}
    };
    
    for (const auto& [ending, replacement] : endings) {
        if (endsWith(result, ending)) {
            result = result.substr(0, result.length() - ending.length());
            if (!replacement.empty()) {
                result += replacement;
            }
            break;
        }
    }
    
    if (result.length() < 2) {
        return word;
    }
    
    return result;
}

std::vector<std::string> RussianStemmer::stemWords(const std::vector<std::string>& words) {
    std::vector<std::string> stems;
    stems.reserve(words.size());
    
    for (const auto& word : words) {
        stems.push_back(stem(word));
    }
    
    return stems;
}

RussianStemmer::StemAnalysis RussianStemmer::analyze(const std::vector<std::string>& words) {
    StemAnalysis analysis;
    
    std::unordered_map<std::string, int> original_unique_map;
    for (const auto& word : words) {
        std::string normalized = normalizeWord(word);
        if (!normalized.empty()) {
            original_unique_map[normalized]++;
        }
    }
    
    analysis.original_unique = original_unique_map.size();
    
    std::unordered_map<std::string, std::vector<std::string>> stem_groups;
    for (const auto& [word, count] : original_unique_map) {
        std::string stemmed = stem(word);
        stem_groups[stemmed].push_back(word);
    }
    
    analysis.stemmed_unique = stem_groups.size();
    analysis.stem_groups = stem_groups;
    
    if (analysis.original_unique > 0) {
        analysis.reduction_percent = (1.0 - static_cast<double>(analysis.stemmed_unique) / 
                                     static_cast<double>(analysis.original_unique)) * 100.0;
    } else {
        analysis.reduction_percent = 0.0;
    }
    
    return analysis;
}