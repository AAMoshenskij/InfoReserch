#include "zipf_analyzer.h"
#include <algorithm>
#include <cmath>
#include <numeric>

ZipfAnalyzer::ZipfAnalyzer() {}

ZipfAnalyzer::~ZipfAnalyzer() {}

std::vector<std::pair<std::string, int>> ZipfAnalyzer::sortByFrequency(
    const std::unordered_map<std::string, int>& freq_map) {
    
    std::vector<std::pair<std::string, int>> freq_vec(freq_map.begin(), freq_map.end());
    
    std::sort(freq_vec.begin(), freq_vec.end(),
             [](const auto& a, const auto& b) {
                 if (a.second == b.second) {
                     return a.first < b.first;
                 }
                 return a.second > b.second;
             });
    
    return freq_vec;
}

ZipfAnalyzer::FrequencyData ZipfAnalyzer::analyzeDistribution(const std::vector<std::string>& tokens) {
    FrequencyData data;
    data.total_terms = tokens.size();
    
    if (tokens.empty()) {
        return data;
    }
    
    std::unordered_map<std::string, int> freq_map;
    for (const auto& token : tokens) {
        freq_map[token]++;
    }
    
    data.unique_terms = freq_map.size();
    data.ranked_terms = sortByFrequency(freq_map);
    
    data.freq_rank_products.reserve(data.ranked_terms.size());
    for (size_t i = 0; i < data.ranked_terms.size(); ++i) {
        int rank = static_cast<int>(i + 1);
        int freq = data.ranked_terms[i].second;
        data.freq_rank_products.push_back(freq * rank);
    }
    
    if (!data.freq_rank_products.empty()) {
        double sum = std::accumulate(data.freq_rank_products.begin(),
                                    data.freq_rank_products.end(), 0.0);
        data.k_estimate = sum / data.freq_rank_products.size();
    }
    
    return data;
}