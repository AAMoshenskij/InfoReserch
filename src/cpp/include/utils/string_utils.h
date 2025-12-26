#ifndef STRING_UTILS_H
#define STRING_UTILS_H

#include <string>
#include <vector>

namespace string_utils {

std::string to_lower(const std::string& str);
std::string to_upper(const std::string& str);
std::string trim(const std::string& str);
std::vector<std::string> split(const std::string& str, char delimiter);
bool starts_with(const std::string& str, const std::string& prefix);
bool ends_with(const std::string& str, const std::string& suffix);
bool contains(const std::string& str, const std::string& substr);
std::string replace_all(const std::string& str, const std::string& from, 
                        const std::string& to);
bool is_digit(const std::string& str);
bool is_alpha(const std::string& str);
bool is_alnum(const std::string& str);
std::string join(const std::vector<std::string>& parts, const std::string& delimiter);

} // namespace string_utils

#endif // STRING_UTILS_H