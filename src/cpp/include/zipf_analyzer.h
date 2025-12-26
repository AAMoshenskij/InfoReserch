#ifndef ZIPF_ANALYZER_H
#define ZIPF_ANALYZER_H

#include <string>
#include <vector>
#include <unordered_map>
#include <utility>

class ZipfAnalyzer {
public:
    ZipfAnalyzer();
    ~ZipfAnalyzer();
    
    struct FrequencyData {
        std::vector<std::pair<std::string, int>> ranked_terms;
        std::vector<double> freq_rank_products;
        double k_estimate;
        size_t total_terms;
        size_t unique_terms;
    };
    
    FrequencyData analyzeDistribution(const std::vector<std::string>& tokens);
    
private:
    std::vector<std::pair<std::string, int>> sortByFrequency(
        const std::unordered_map<std::string, int>& freq_map);
};

#endif // ZIPF_ANALYZER_H