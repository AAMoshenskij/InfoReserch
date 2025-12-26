#include "../src/cpp/include/stemmer.h"
#include <iostream>
#include <vector>

int main() {
    std::cout << "Тестирование стеммера..." << std::endl;
    
    RussianStemmer stemmer;
    
    // Тестовые слова
    std::vector<std::string> test_words = {
        "бежал", "бежала", "бежали", "бежать",
        "красивый", "красивая", "красивые", "красиво",
        "дом", "дома", "дому", "домом",
        "читать", "читаю", "читает", "читали",
        "быстрый", "быстрая", "быстрые", "быстро",
        "собака", "собаки", "собаке", "собакой"
    };
    
    std::cout << "Тестовые слова:" << std::endl;
    for (const auto& word : test_words) {
        std::cout << word << " ";
    }
    std::cout << std::endl;
    
    // Стемминг
    std::cout << "\nРезультаты стемминга:" << std::endl;
    for (const auto& word : test_words) {
        std::string stem = stemmer.stem(word);
        std::cout << word << " -> " << stem << std::endl;
    }
    
    // Анализ
    auto analysis = stemmer.analyze(test_words);
    
    std::cout << "\nСтатистика:" << std::endl;
    std::cout << "Исходных слов: " << analysis.original_unique << std::endl;
    std::cout << "Уникальных стемов: " << analysis.stemmed_unique << std::endl;
    std::cout << "Сокращение словаря: " << analysis.reduction_percent << "%" << std::endl;
    
    std::cout << "\nГруппы стемов (первые 3):" << std::endl;
    int count = 0;
    for (const auto& [stem, words] : analysis.stem_groups) {
        if (words.size() > 1) {
            std::cout << "Стем '" << stem << "': ";
            for (size_t i = 0; i < std::min(words.size(), size_t(3)); ++i) {
                std::cout << words[i] << " ";
            }
            if (words.size() > 3) {
                std::cout << "...";
            }
            std::cout << " (всего " << words.size() << " слов)" << std::endl;
            
            if (++count >= 3) break;
        }
    }
    
    return 0;
}