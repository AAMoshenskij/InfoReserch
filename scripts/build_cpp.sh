#!/bin/bash
# Скрипт сборки C++ библиотеки для ЛР3

echo "Сборка C++ библиотеки для поисковой системы..."

# Создаем директории
mkdir -p build
mkdir -p lib

# Удаляем старую библиотеку
rm -f build/*.o
rm -f lib/*.so

# Компилируем все файлы
echo "Компиляция исходных файлов..."
g++ -c -std=c++17 -Wall -Wextra -O2 -fPIC \
    src/cpp/src/tokenizer.cpp \
    src/cpp/src/stemmer.cpp \
    src/cpp/src/zipf_analyzer.cpp \
    src/cpp/src/c_interface.cpp \
    src/cpp/src/utils/string_utils.cpp \
    -I src/cpp/include

# Создаем библиотеку
echo "Создание библиотеки..."
g++ -shared -o lib/libsearch_engine.so \
    tokenizer.o stemmer.o zipf_analyzer.o c_interface.o string_utils.o

# Копируем библиотеку в build
cp lib/libsearch_engine.so build/

# Очистка временных файлов
rm -f *.o

echo "Библиотека собрана: build/libsearch_engine.so"
echo "Проверка библиотеки..."
if [ -f "build/libsearch_engine.so" ]; then
    echo "✅ Успешно!"
    ls -la build/libsearch_engine.so
else
    echo "❌ Ошибка при создании библиотеки!"
    exit 1
fi