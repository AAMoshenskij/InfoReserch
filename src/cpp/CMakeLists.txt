cmake_minimum_required(VERSION 3.10)
project(SearchEngineLab3)

# Настройка стандарта C++
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Опции
option(BUILD_TESTS "Build tests" ON)

# Пути к исходным файлам (относительно корня проекта)
set(PROJECT_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../..")  # Переходим на 2 уровня вверх

# Указываем исходные файлы для библиотеки
set(LIB_SOURCES
    ${PROJECT_ROOT}/src/cpp/src/tokenizer.cpp
    ${PROJECT_ROOT}/src/cpp/src/stemmer.cpp
    ${PROJECT_ROOT}/src/cpp/src/zipf_analyzer.cpp
    ${PROJECT_ROOT}/src/cpp/src/c_interface.cpp
    ${PROJECT_ROOT}/src/cpp/src/utils/string_utils.cpp
)

set(LAB4_SOURCES
    ${PROJECT_ROOT}/src/cpp/src/indexer.cpp
    ${PROJECT_ROOT}/src/cpp/src/storage.cpp
)

set(LAB5_SOURCES
    ${PROJECT_ROOT}/src/cpp/src/searcher.cpp
    ${PROJECT_ROOT}/src/cpp/src/query_parser.cpp
)

# Проверяем существование файлов
foreach(source ${LIB_SOURCES})
    if(NOT EXISTS ${source})
        message(WARNING "File not found: ${source}")
    endif()
endforeach()

set(ALL_SOURCES 
    ${LAB4_SOURCES}
    ${LAB5_SOURCES}
    ${LIB_SOURCES}
)

# Создаем старую библиотеку (для ЛР3)
add_library(search_engine SHARED ${LIB_SOURCES})

# Создаем новую библиотеку (для ЛР4-5)
add_library(search_engine_full SHARED ${ALL_SOURCES})

# Включение заголовочных файлов
target_include_directories(search_engine PUBLIC
    ${PROJECT_ROOT}/src/cpp/include
)

target_include_directories(search_engine_full PUBLIC
    ${PROJECT_ROOT}/src/cpp/include
)

# Флаги компиляции
if(CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
    target_compile_options(search_engine PRIVATE -Wall -Wextra -O2 -fPIC)
    target_compile_options(search_engine_full PRIVATE -Wall -Wextra -O2 -fPIC)
endif()

# Для Windows
if(WIN32)
    add_definitions(-DSTEMMER_EXPORTS -DTOKENIZER_EXPORTS -DZIPF_ANALYZER_EXPORTS)
endif()

# Опциональные тесты
if(BUILD_TESTS)
    # Проверяем существование тестовых файлов
    if(EXISTS ${PROJECT_ROOT}/src/cpp/tests/test_tokenizer.cpp)
        add_executable(test_tokenizer ${PROJECT_ROOT}/src/cpp/tests/test_tokenizer.cpp)
        target_link_libraries(test_tokenizer search_engine)
    else()
        message(WARNING "Test file not found: ${PROJECT_ROOT}/src/cpp/tests/test_tokenizer.cpp")
    endif()
    
    if(EXISTS ${PROJECT_ROOT}/src/cpp/tests/test_stemmer.cpp)
        add_executable(test_stemmer ${PROJECT_ROOT}/src/cpp/tests/test_stemmer.cpp)
        target_link_libraries(test_stemmer search_engine)
    else()
        message(WARNING "Test file not found: ${PROJECT_ROOT}/src/cpp/tests/test_stemmer.cpp")
    endif()

    if(EXISTS ${PROJECT_ROOT}/src/cpp/tests/test_indexer.cpp)
        add_executable(test_indexer ${PROJECT_ROOT}/src/cpp/tests/test_indexer.cpp)
        target_link_libraries(test_indexer search_engine_full)
    else()
        message(WARNING "Test file not found: ${PROJECT_ROOT}/src/cpp/tests/test_indexer.cpp")
    endif()

    if(EXISTS ${PROJECT_ROOT}/src/cpp/tests/test_searcher.cpp)
        add_executable(test_searcher ${PROJECT_ROOT}/src/cpp/tests/test_searcher.cpp)
        target_link_libraries(test_searcher search_engine_full)
    else()
        message(WARNING "Test file not found: ${PROJECT_ROOT}/src/cpp/tests/test_searcher.cpp")
    endif()

    if(EXISTS ${PROJECT_ROOT}/src/cpp/tests/test_query_parser.cpp)
        add_executable(test_query_parser ${PROJECT_ROOT}/src/cpp/tests/test_query_parser.cpp)
        target_link_libraries(test_query_parser search_engine_full)
    else()
        message(WARNING "Test file not found: ${PROJECT_ROOT}/src/cpp/tests/test_query_parser.cpp")
    endif()

endif()

if(UNIX AND NOT APPLE)
    target_link_libraries(search_engine_full m)  # математическая библиотека
endif()

# Установка библиотек
install(TARGETS search_engine search_engine_full
    LIBRARY DESTINATION lib
    ARCHIVE DESTINATION lib
    RUNTIME DESTINATION bin
)