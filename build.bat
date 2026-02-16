@echo off

REM Активация виртуального окружения
call .venv\Scripts\activate

echo Установка зависимостей...
pip install pandas pyinstaller

echo Сборка EXE файла...
pyinstaller --onefile --windowed --name=CSV_Processor --clean csv_processor_one_output.py

echo Копирование файлов...
if exist dict.json (
    copy dict.json dist\
) else (
    echo Файл dict.json не найден, сборка продолжается без него.
)

echo.
echo =========================================
echo Готово! EXE файл находится в папке dist\
echo =========================================
pausehttps://chat.deepseek.com/a/chat/s/7984b695-9fdb-456b-b3a3-f103b9a4c1f1