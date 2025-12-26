#ifndef QUERY_PARSER_H
#define QUERY_PARSER_H

#include <string>
#include <vector>
#include <memory>
#include <unordered_set>
#include <unordered_map>

// Абстрактный узел AST
class QueryNode {
public:
    virtual ~QueryNode() = default;
    virtual std::unordered_set<uint32_t> evaluate(
        const std::unordered_map<std::string, std::vector<uint32_t>>& index) const = 0;
    virtual std::string toString() const = 0;
};

// Терминальный узел (термин)
class TermNode : public QueryNode {
public:
    explicit TermNode(const std::string& term) : term_(term) {}
    
    std::unordered_set<uint32_t> evaluate(
        const std::unordered_map<std::string, std::vector<uint32_t>>& index) const override;
    
    std::string toString() const override {
        return term_;
    }
    
private:
    std::string term_;
};

// Узел NOT
class NotNode : public QueryNode {
public:
    explicit NotNode(std::unique_ptr<QueryNode> operand)
        : operand_(std::move(operand)) {}
    
    std::unordered_set<uint32_t> evaluate(
        const std::unordered_map<std::string, std::vector<uint32_t>>& index) const override;
    
    std::string toString() const override {
        return "!(" + operand_->toString() + ")";
    }
    
private:
    std::unique_ptr<QueryNode> operand_;
};

// Бинарные операторы
class BinaryOpNode : public QueryNode {
public:
    BinaryOpNode(std::unique_ptr<QueryNode> left, 
                std::unique_ptr<QueryNode> right)
        : left_(std::move(left)), right_(std::move(right)) {}
    
protected:
    std::unique_ptr<QueryNode> left_;
    std::unique_ptr<QueryNode> right_;
};

// AND оператор
class AndNode : public BinaryOpNode {
public:
    using BinaryOpNode::BinaryOpNode;
    
    std::unordered_set<uint32_t> evaluate(
        const std::unordered_map<std::string, std::vector<uint32_t>>& index) const override;
    
    std::string toString() const override {
        return "(" + left_->toString() + " && " + right_->toString() + ")";
    }
};

// OR оператор
class OrNode : public BinaryOpNode {
public:
    using BinaryOpNode::BinaryOpNode;
    
    std::unordered_set<uint32_t> evaluate(
        const std::unordered_map<std::string, std::vector<uint32_t>>& index) const override;
    
    std::string toString() const override {
        return "(" + left_->toString() + " || " + right_->toString() + ")";
    }
};

// Парсер запросов
class QueryParser {
public:
    QueryParser();
    ~QueryParser();
    
    std::unique_ptr<QueryNode> parse(const std::string& query);
    
    // Для тестирования
    static std::vector<std::string> tokenizeQuery(const std::string& query);
    
private:
    struct Token {
        enum Type {
            TERM,           // Термин
            AND_OP,         // &&
            OR_OP,          // ||
            NOT_OP,         // !
            LPAREN,         // (
            RPAREN,         // )
            END             // Конец
        };
        
        Type type;
        std::string value;
        
        Token(Type t = END, const std::string& v = "") : type(t), value(v) {}
    };
    
    std::vector<Token> tokens_;
    size_t current_pos_;
    
    std::vector<Token> lex(const std::string& query);
    std::unique_ptr<QueryNode> parseExpression();
    std::unique_ptr<QueryNode> parseTerm();
    std::unique_ptr<QueryNode> parseFactor();
    
    Token currentToken() const;
    Token nextToken();
    bool match(Token::Type type);
};

#endif // QUERY_PARSER_H