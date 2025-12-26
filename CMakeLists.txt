cmake_minimum_required(VERSION 3.10)
project(SearchEngineLab3)

# Настройка стандарта C++
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Опции
option(BUILD_TESTS "Build tests" ON)

# Для Windows
if(WIN32)
    add_definitions(-DSTEMMER_EXPORTS -DTOKENIZER_EXPORTS -DZIPF_ANALYZER_EXPORTS)
endif()

# Указываем исходные файлы для библиотеки
set(LIB_SOURCES
    src/cpp/src/tokenizer.cpp
    src/cpp/src/stemmer.cpp
    src/cpp/src/zipf_analyzer.cpp
    src/cpp/src/c_interface.cpp
    src/cpp/src/utils/string_utils.cpp
)

# Проверяем существование файлов
foreach(source ${LIB_SOURCES})
    if(NOT EXISTS ${source})
        message(WARNING "File not found: ${source}")
    endif()
endforeach()

# Создание библиотеки
add_library(search_engine SHARED ${LIB_SOURCES})

# Включение заголовочных файлов
target_include_directories(search_engine PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/src/cpp/include
)

# Флаги компиляции
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options(search_engine PRIVATE -Wall -Wextra -O2 -fPIC)
    if(APPLE)
        target_link_options(search_engine PRIVATE -undefined dynamic_lookup)
    endif()
endif()

# Опциональные тесты
if(BUILD_TESTS)
    # Тест токенизатора
    add_executable(test_tokenizer tests/test_tokenizer.cpp)
    target_link_libraries(test_tokenizer search_engine)
    
    # Тест стеммера
    add_executable(test_stemmer tests/test_stemmer.cpp)
    target_link_libraries(test_stemmer search_engine)
endif()

# Установка библиотеки
install(TARGETS search_engine
    LIBRARY DESTINATION lib
    ARCHIVE DESTINATION lib
    RUNTIME DESTINATION bin
)