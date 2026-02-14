import pandas as pd
import json
import os
import sys

def apply_dictionary_simple(input_csv, dict_file, output_csv=None):
    """
    Применяет простой словарь {фраза: сокращение} к TEXTBOX4 и TEXTBOX5
    
    Args:
        input_csv: входной CSV файл
        dict_file: JSON файл со словарём
        output_csv: выходной файл
    """
    
    print(f"📁 Входной файл: {input_csv}")
    print(f"📚 Словарь: {dict_file}")
    
    # Проверяем файлы
    if not os.path.exists(input_csv):
        print(f"❌ Файл не найден: {input_csv}")
        return None
    
    if not os.path.exists(dict_file):
        print(f"❌ Словарь не найден: {dict_file}")
        print(f"Сначала создайте словарь через extract_to_dict.py")
        return None
    
    # Загружаем данные
    try:
        df = pd.read_csv(input_csv, sep=';', encoding='windows-1251')
        original_df = df.copy()
        print(f"✓ CSV загружен: {len(df)} строк, {len(df.columns)} колонок")
    except Exception as e:
        print(f"❌ Ошибка загрузки CSV: {e}")
        return None
    
    try:
        with open(dict_file, 'r', encoding='utf-8') as f:
            dictionary = json.load(f)
        print(f"✓ Словарь загружен: {len(dictionary)} замен")
    except Exception as e:
        print(f"❌ Ошибка загрузки словаря: {e}")
        return None
    
    if not dictionary:
        print("⚠ Словарь пустой! Добавьте записи в формате:")
        print('  {"Щит автоматики. ЩА.": "ЩА"}')
        return None
    
    # Функция для применения словаря
    def apply_replacements(text):
        if pd.isna(text):
            return text
        
        result = str(text)
        
        # Сортируем по длине (сначала самые длинные фразы)
        for full_phrase, short_version in sorted(dictionary.items(), 
                                                key=lambda x: len(x[0]), 
                                                reverse=True):
            if full_phrase in result:
                result = result.replace(full_phrase, short_version)
        
        return result
    
    # Обрабатываем ТОЛЬКО TEXTBOX4 и TEXTBOX5
    processed_cols = []
    changes_count = 0
    
    for col in ['TEXTBOX4', 'TEXTBOX5']:
        if col in df.columns:
            print(f"\n🔧 Обработка {col}:")
            
            # Подсчитываем изменения
            col_changes = 0
            for i in range(len(df)):
                old_val = original_df.at[i, col]
                new_val = apply_replacements(old_val)
                
                if str(old_val) != str(new_val):
                    col_changes += 1
                    df.at[i, col] = new_val
            
            changes_count += col_changes
            processed_cols.append(col)
            print(f"  Изменено строк: {col_changes}")
        else:
            print(f"\n⚠ Колонка {col} не найдена, пропускаю")
    
    # Сохраняем результат
    if output_csv is None:
        # Автоматическое имя: имя_файла_processed.csv
        base_name = os.path.splitext(input_csv)[0]
        output_csv = f"{base_name}_processed.csv"
    
    # СОЗДАЕМ НОВЫЙ DataFrame С ДВОЙНЫМ КОЛИЧЕСТВОМ СТРОК
    print(f"\n🔄 Создание двойных строк...")
    
    # Получаем список всех колонок
    all_columns = list(df.columns)
    
    # Создаем новый DataFrame с теми же колонками
    result_df = pd.DataFrame(columns=all_columns)
    
    # Для каждой строки создаем две строки
    for i in range(len(df)):
        # Копируем текущую строку
        current_row = df.iloc[i].copy()
        
        # Первая строка: оставляем как есть (TEXTBOX4;TEXTBOX5;)
        row1 = current_row.copy()
        result_df = pd.concat([result_df, pd.DataFrame([row1])], ignore_index=True)
        
        # Вторая строка: меняем местами TEXTBOX4 и TEXTBOX5
        row2 = current_row.copy()
        if 'TEXTBOX4' in df.columns and 'TEXTBOX5' in df.columns:
            # Меняем местами значения TEXTBOX4 и TEXTBOX5
            textbox4_val = row2['TEXTBOX4']
            textbox5_val = row2['TEXTBOX5']
            row2['TEXTBOX4'] = textbox5_val
            row2['TEXTBOX5'] = textbox4_val
        
        result_df = pd.concat([result_df, pd.DataFrame([row2])], ignore_index=True)
    
    # Сохраняем в файл
    result_df.to_csv(output_csv, sep=';', index=False, encoding='windows-1251')
    
    print(f"\n✅ Готово!")
    print(f"📄 Результат сохранён в: {output_csv}")
    print(f"📊 Обработано колонок: {len(processed_cols)}")
    print(f"🔄 Всего изменений: {changes_count}")
    print(f"📈 Количество строк увеличено: {len(df)} → {len(result_df)}")
    
    # Показываем примеры
    if changes_count > 0 and len(result_df) >= 2:
        print(f"\n📋 Примеры первых двух строк:")
        
        # Показываем первую пару строк
        print(f"\n--- Первая пара строк ---")
        
        # Показываем значения для всех колонок
        for col in all_columns:
            if col in result_df.columns:
                if col in ['TEXTBOX4', 'TEXTBOX5']:
                    print(f"{col}:")
                    print(f"  Строка 1: {result_df.at[0, col]}")
                    print(f"  Строка 2: {result_df.at[1, col]}")
                else:
                    # Для остальных колонок значения одинаковые
                    print(f"{col}: {result_df.at[0, col]}")
    
    return result_df

def main():
    """Основная функция"""
    
    if len(sys.argv) < 3:
        print("Применение простого словаря {фраза: сокращение}")
        print("=" * 60)
        print("Использование:")
        print("  python apply_dict.py <input.csv> <dictionary.json> [output.csv]")
        print("")
        print("Примеры:")
        print("  python apply_dict.py Книга1.csv my_dict.json")
        print("  python apply_dict.py Книга1.csv my_dict.json Результат.csv")
        print("")
        print("Примечание: Каждая строка будет записана дважды:")
        print("  1. TEXTBOX4;TEXTBOX5; (исходный порядок)")
        print("  2. TEXTBOX5;TEXTBOX4; (обратный порядок)")
        print("")
        print("Формат словаря (my_dict.json):")
        print('  {')
        print('    "Щит автоматики. ЩА.": "ЩА",')
        print('    "Шкаф управления котлом": "ШУК"')
        print('  }')
        return
    
    input_csv = sys.argv[1]
    dict_file = sys.argv[2]
    output_csv = sys.argv[3] if len(sys.argv) > 3 else None
    
    apply_dictionary_simple(input_csv, dict_file, output_csv)

if __name__ == "__main__":
    main()
    