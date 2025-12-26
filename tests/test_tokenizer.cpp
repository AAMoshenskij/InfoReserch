#include "../src/cpp/include/tokenizer.h"
#include <iostream>
#include <vector>

int main() {
    std::cout << "Тестирование токенизатора..." << std::endl;
    
    Tokenizer tokenizer("ru");
    
    // Тестовый текст
    std::string text = "Это тестовый текст для проверки работы токенизатора. "
                      "В тексте содержатся разные слова: дом, дома, домашний. "
                      "А также числа 123 и 45.67.";
    
    // Токенизация
    auto tokens = tokenizer.tokenize(text, true);
    
    std::cout << "Текст: " << text << std::endl;
    std::cout << "Токенов найдено: " << tokens.size() << std::endl;
    
    std::cout << "Токены: ";
    for (const auto& token : tokens) {
        std::cout << token << " ";
    }
    std::cout << std::endl;
    
    // Анализ текста
    auto stats = tokenizer.analyzeText(text);
    
    std::cout << "\nСтатистика:" << std::endl;
    std::cout << "Всего токенов: " << stats.total_tokens << std::endl;
    std::cout << "Уникальных токенов: " << stats.unique_tokens << std::endl;
    std::cout << "Средняя длина токена: " << stats.avg_token_length << std::endl;
    std::cout << "Лексическое разнообразие: " << stats.lexical_diversity << std::endl;
    
    std::cout << "\nСамые частые токены:" << std::endl;
    for (size_t i = 0; i < std::min(stats.most_common.size(), size_t(5)); ++i) {
        std::cout << "  " << stats.most_common[i].first 
                  << ": " << stats.most_common[i].second << std::endl;
    }
    
    return 0;
}