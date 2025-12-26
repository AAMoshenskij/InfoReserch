#include "query_parser.h"
#include <cctype>
#include <algorithm>
#include <iostream>

QueryParser::QueryParser() : current_pos_(0) {}

QueryParser::~QueryParser() {}

std::vector<std::string> QueryParser::tokenizeQuery(const std::string& query) {
    std::vector<std::string> tokens;
    std::string current;
    
    for (size_t i = 0; i < query.size(); ++i) {
        char c = query[i];
        
        if (std::isspace(c)) {
            if (!current.empty()) {
                tokens.push_back(current);
                current.clear();
            }
        }
        else if (c == '(' || c == ')' || c == '!') {
            if (!current.empty()) {
                tokens.push_back(current);
                current.clear();
            }
            tokens.push_back(std::string(1, c));
        }
        else if (c == '&' && i + 1 < query.size() && query[i + 1] == '&') {
            if (!current.empty()) {
                tokens.push_back(current);
                current.clear();
            }
            tokens.push_back("&&");
            ++i;
        }
        else if (c == '|' && i + 1 < query.size() && query[i + 1] == '|') {
            if (!current.empty()) {
                tokens.push_back(current);
                current.clear();
            }
            tokens.push_back("||");
            ++i;
        }
        else {
            current += c;
        }
    }
    
    if (!current.empty()) {
        tokens.push_back(current);
    }
    
    return tokens;
}

std::unique_ptr<QueryNode> QueryParser::parse(const std::string& query) {
    tokens_ = lex(query);
    current_pos_ = 0;
    
    if (tokens_.empty()) {
        return nullptr;
    }
    
    return parseExpression();
}

std::vector<QueryParser::Token> QueryParser::lex(const std::string& query) {
    std::vector<Token> tokens;
    std::string processed = query;
    
    // Нормализуем пробелы
    std::transform(processed.begin(), processed.end(), processed.begin(),
                  [](unsigned char c){ return std::isspace(c) ? ' ' : c; });
    
    size_t pos = 0;
    while (pos < processed.size()) {
        char c = processed[pos];
        
        if (std::isspace(c)) {
            ++pos;
            continue;
        }
        
        if (c == '(') {
            tokens.emplace_back(Token::LPAREN, "(");
            ++pos;
        }
        else if (c == ')') {
            tokens.emplace_back(Token::RPAREN, ")");
            ++pos;
        }
        else if (c == '!') {
            tokens.emplace_back(Token::NOT_OP, "!");
            ++pos;
        }
        else if (c == '&' && pos + 1 < processed.size() && processed[pos + 1] == '&') {
            tokens.emplace_back(Token::AND_OP, "&&");
            pos += 2;
        }
        else if (c == '|' && pos + 1 < processed.size() && processed[pos + 1] == '|') {
            tokens.emplace_back(Token::OR_OP, "||");
            pos += 2;
        }
        else {
            // Собираем термин
            std::string term;
            while (pos < processed.size() && !std::isspace(processed[pos]) &&
                   processed[pos] != '(' && processed[pos] != ')' &&
                   processed[pos] != '!' &&
                   !(processed[pos] == '&' && pos + 1 < processed.size() && 
                     processed[pos + 1] == '&') &&
                   !(processed[pos] == '|' && pos + 1 < processed.size() && 
                     processed[pos + 1] == '|')) {
                term += processed[pos];
                ++pos;
            }
            
            if (!term.empty()) {
                // Приводим к нижнему регистру
                std::transform(term.begin(), term.end(), term.begin(),
                              [](unsigned char ch){ return std::tolower(ch); });
                tokens.emplace_back(Token::TERM, term);
            }
        }
    }
    
    tokens.emplace_back(Token::END, "");
    return tokens;
}

std::unique_ptr<QueryNode> QueryParser::parseExpression() {
    auto left = parseTerm();
    
    while (currentToken().type == Token::OR_OP) {
        nextToken(); // Пропускаем '||'
        auto right = parseTerm();
        left = std::make_unique<OrNode>(std::move(left), std::move(right));
    }
    
    return left;
}

std::unique_ptr<QueryNode> QueryParser::parseTerm() {
    auto left = parseFactor();
    
    while (currentToken().type == Token::AND_OP || 
           currentToken().type == Token::TERM ||
           currentToken().type == Token::LPAREN) {
        if (currentToken().type == Token::AND_OP) {
            nextToken(); // Пропускаем '&&'
        }
        
        auto right = parseFactor();
        left = std::make_unique<AndNode>(std::move(left), std::move(right));
    }
    
    return left;
}

std::unique_ptr<QueryNode> QueryParser::parseFactor() {
    Token token = currentToken();
    
    if (token.type == Token::LPAREN) {
        nextToken(); // Пропускаем '('
        auto expr = parseExpression();
        
        if (currentToken().type != Token::RPAREN) {
            std::cerr << "Ошибка: ожидается ')'" << std::endl;
            return nullptr;
        }
        
        nextToken(); // Пропускаем ')'
        return expr;
    }
    else if (token.type == Token::NOT_OP) {
        nextToken(); // Пропускаем '!'
        auto operand = parseFactor();
        return std::make_unique<NotNode>(std::move(operand));
    }
    else if (token.type == Token::TERM) {
        auto term_node = std::make_unique<TermNode>(token.value);
        nextToken();
        return term_node;
    }
    else {
        std::cerr << "Ошибка парсинга: неожиданный токен" << std::endl;
        return nullptr;
    }
}

QueryParser::Token QueryParser::currentToken() const {
    if (current_pos_ < tokens_.size()) {
        return tokens_[current_pos_];
    }
    return Token(Token::END, "");
}

QueryParser::Token QueryParser::nextToken() {
    if (current_pos_ < tokens_.size()) {
        return tokens_[current_pos_++];
    }
    return Token(Token::END, "");
}

bool QueryParser::match(Token::Type type) {
    if (currentToken().type == type) {
        nextToken();
        return true;
    }
    return false;
}

// Реализация методов узлов AST

std::unordered_set<uint32_t> TermNode::evaluate(
    const std::unordered_map<std::string, std::vector<uint32_t>>& index) const {
    
    auto it = index.find(term_);
    if (it != index.end()) {
        return std::unordered_set<uint32_t>(it->second.begin(), it->second.end());
    }
    return {};
}

std::unordered_set<uint32_t> NotNode::evaluate(
    const std::unordered_map<std::string, std::vector<uint32_t>>& index) const {
    
    auto operand_result = operand_->evaluate(index);
    
    // Для NOT нужен полный список документов
    // В реальной реализации нужно знать общее количество документов
    std::unordered_set<uint32_t> all_docs;
    for (const auto& [term, docs] : index) {
        all_docs.insert(docs.begin(), docs.end());
    }
    
    std::unordered_set<uint32_t> result;
    for (uint32_t doc_id : all_docs) {
        if (operand_result.find(doc_id) == operand_result.end()) {
            result.insert(doc_id);
        }
    }
    
    return result;
}

std::unordered_set<uint32_t> AndNode::evaluate(
    const std::unordered_map<std::string, std::vector<uint32_t>>& index) const {
    
    auto left_result = left_->evaluate(index);
    auto right_result = right_->evaluate(index);
    
    if (left_result.empty() || right_result.empty()) {
        return {};
    }
    
    std::unordered_set<uint32_t> result;
    for (uint32_t doc_id : left_result) {
        if (right_result.find(doc_id) != right_result.end()) {
            result.insert(doc_id);
        }
    }
    
    return result;
}

std::unordered_set<uint32_t> OrNode::evaluate(
    const std::unordered_map<std::string, std::vector<uint32_t>>& index) const {
    
    auto left_result = left_->evaluate(index);
    auto right_result = right_->evaluate(index);
    
    std::unordered_set<uint32_t> result = left_result;
    result.insert(right_result.begin(), right_result.end());
    
    return result;
}

// C-интерфейс
extern "C" {
    void* create_query_parser() {
        return new QueryParser();
    }
    
    void destroy_query_parser(void* parser) {
        delete static_cast<QueryParser*>(parser);
    }
    
    void* parse_query(void* parser, const char* query_str) {
        try {
            QueryParser* qp = static_cast<QueryParser*>(parser);
            return qp->parse(query_str).release();
        } catch (...) {
            return nullptr;
        }
    }
}