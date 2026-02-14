import pandas as pd
import json
import os
from collections import Counter
from pathlib import Path
import sys

def extract_to_dictionary(csv_file, existing_dict=None, min_count=2):
    """
    Извлекает часто встречающиеся фразы из TEXTBOX4 и TEXTBOX5
    и добавляет их в существующий словарь
    
    Args:
        csv_file: путь к CSV файлу
        existing_dict: существующий словарь {фраза: сокращение}
        min_count: минимальное количество повторений
    """
    
    print(f"Извлекаю фразы из файла: {csv_file}")
    print(f"Минимальное количество повторений: {min_count}")
    
    # Загружаем существующий словарь
    if existing_dict is None:
        dictionary = {}
    else:
        dictionary = existing_dict.copy()
    
    # Читаем CSV
    try:
        df = pd.read_csv(csv_file, sep=';', encoding='utf-8')
    except Exception as e:
        print(f"❌ Ошибка чтения файла: {e}")
        return dictionary
    
    print(f"✓ Файл загружен: {len(df)} строк")
    
    # Собираем тексты из TEXTBOX4 и TEXTBOX5
    all_texts = []
    
    for col in ['TEXTBOX4', 'TEXTBOX5']:
        if col in df.columns:
            texts = df[col].dropna().astype(str).tolist()
            all_texts.extend(texts)
            print(f"  Колонка '{col}': {len(texts)} текстов")
        else:
            print(f"  ⚠ Колонка '{col}' не найдена")
    
    if not all_texts:
        print("❌ Не найдено текстов для анализа")
        return dictionary
    
    # Подсчитываем частые фразы
    text_counter = Counter(all_texts)
    
    # Фильтруем по минимальному количеству повторений
    frequent_texts = {text: count for text, count in text_counter.items() 
                     if count >= min_count}
    
    print(f"\nНайдено частых фраз: {len(frequent_texts)}")
    
    # Предлагаем новые фразы для добавления в словарь
    new_phrases = []
    for text, count in sorted(frequent_texts.items(), key=lambda x: x[1], reverse=True):
        # Пропускаем если уже есть в словаре
        if text not in dictionary:
            new_phrases.append((text, count))
    
    if new_phrases:
        print(f"\nНовые фразы для добавления в словарь:")
        print("-" * 80)
        
        for i, (text, count) in enumerate(new_phrases[:20], 1):  # Показываем первые 20
            print(f"{i:2d}. '{text[:60]}...' (встречается {count} раз)")
        
        if len(new_phrases) > 20:
            print(f"... и ещё {len(new_phrases) - 20} фраз")
        
        print("-" * 80)
        
        # Спрашиваем что добавить
        print("\nКакие фразы добавить в словарь?")
        print("1. Добавить все новые фразы")
        print("2. Выбрать конкретные фразы")
        print("3. Не добавлять ничего")
        
        choice = input("Ваш выбор (1-3): ").strip()
        
        if choice == '1':
            # Добавляем все новые фразы
            for text, count in new_phrases:
                # Предлагаем автоматическое сокращение
                suggestion = suggest_shortening(text)
                if suggestion:
                    dictionary[text] = suggestion
                    print(f"  Добавлено: '{text[:40]}...' → '{suggestion}'")
            
            print(f"\n✓ Добавлено {len(new_phrases)} фраз в словарь")
            
        elif choice == '2':
            # Выбор конкретных фраз
            print("\nВведите номера фраз для добавления (через запятую):")
            print("Например: 1,3,5 или 1-5")
            
            selection = input("Номера: ").strip()
            
            if selection:
                selected_indices = parse_selection(selection, len(new_phrases))
                
                for idx in selected_indices:
                    if 0 <= idx < len(new_phrases):
                        text, count = new_phrases[idx]
                        suggestion = suggest_shortening(text)
                        
                        # Показываем предложение и спрашиваем подтверждение
                        print(f"\nФраза {idx+1}: '{text}'")
                        print(f"Предлагаемое сокращение: '{suggestion}'")
                        
                        custom = input("Введите своё сокращение (Enter для принятия предложения): ").strip()
                        if custom:
                            suggestion = custom
                        
                        dictionary[text] = suggestion
                        print(f"✓ Добавлено: '{text[:40]}...' → '{suggestion}'")
    
    return dictionary

def suggest_shortening(text):
    """Предлагает автоматическое сокращение для фразы"""
    
    # Если уже короткая, оставляем как есть
    if len(text) <= 20:
        return text
    
    # Стандартные замены
    replacements = {
        'Щит автоматики. ЩА.': 'ЩА',
        'Щит автоматики': 'ЩА',
        'Щит управления': 'ЩУ',
        'Кабель силовой': 'КС',
        'Провод монтажный': 'ПрМ',
        'Шкаф управления': 'ШУ',
        'Управление вентилятором': 'УВ',
        'Управление насосом': 'УН',
        '.': '',  # Убираем точки
        '  ': ' ',  # Двойные пробелы
    }
    
    # Применяем стандартные замены
    result = text
    for full, short in replacements.items():
        if full in result:
            result = result.replace(full, short)
    
    # Если всё ещё длинная, обрезаем
    if len(result) > 30:
        result = result[:27] + '...'
    
    return result

def parse_selection(selection_str, max_index):
    """Парсит строку выбора типа '1,3,5' или '1-5'"""
    indices = set()
    
    for part in selection_str.split(','):
        part = part.strip()
        if '-' in part:
            start, end = map(int, part.split('-'))
            indices.update(range(start-1, end))
        else:
            try:
                indices.add(int(part) - 1)
            except ValueError:
                pass
    
    # Фильтруем валидные индексы
    return [i for i in indices if 0 <= i < max_index]

def save_dictionary(dictionary, output_file):
    """Сохраняет словарь в JSON файл"""
    # Сортируем по ключам для удобства
    sorted_dict = dict(sorted(dictionary.items()))
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(sorted_dict, f, ensure_ascii=False, indent=2)
    
    print(f"\n✓ Словарь сохранён в: {output_file}")
    print(f"  Всего записей: {len(dictionary)}")

def load_dictionary(dict_file):
    """Загружает словарь из JSON файла"""
    if os.path.exists(dict_file):
        try:
            with open(dict_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            print(f"⚠ Не удалось загрузить словарь {dict_file}, создаю новый")
    return {}

def main():
    """Основная функция"""
    
    if len(sys.argv) < 2:
        print("Извлечение фраз в простой словарь {фраза: сокращение}")
        print("=" * 60)
        print("Использование:")
        print("  python extract_to_dict.py <input.csv> [dictionary.json]")
        print("")
        print("Параметры:")
        print("  --min-count 2       Минимальное количество повторений")
        print("  --update           Обновить существующий словарь")
        print("")
        print("Примеры:")
        print("  python extract_to_dict.py Книга1.csv")
        print("  python extract_to_dict.py Книга1.csv my_dict.json")
        print("  python extract_to_dict.py Книга1.csv --update")
        print("  python extract_to_dict.py Книга1.csv --min-count 3")
        return
    
    # Парсим аргументы
    input_file = sys.argv[1]
    dict_file = None
    min_count = 2
    update_mode = False
    
    i = 2
    while i < len(sys.argv):
        if sys.argv[i] == '--min-count' and i + 1 < len(sys.argv):
            min_count = int(sys.argv[i + 1])
            i += 2
        elif sys.argv[i] == '--update':
            update_mode = True
            i += 1
        elif not sys.argv[i].startswith('--') and dict_file is None:
            dict_file = sys.argv[i]
            i += 1
        else:
            i += 1
    
    if not os.path.exists(input_file):
        print(f"❌ Файл не найден: {input_file}")
        return
    
    # Определяем файл словаря
    if dict_file is None:
        if update_mode:
            dict_file = "dictionary.json"
        else:
            input_path = Path(input_file)
            dict_file = f"{input_path.stem}_dict.json"
    
    # Загружаем существующий словарь если обновляем
    if update_mode and os.path.exists(dict_file):
        existing_dict = load_dictionary(dict_file)
        print(f"Загружен существующий словарь: {dict_file}")
        print(f"Записей в словаре: {len(existing_dict)}")
    else:
        existing_dict = {}
    
    # Извлекаем фразы и обновляем словарь
    new_dict = extract_to_dictionary(
        csv_file=input_file,
        existing_dict=existing_dict,
        min_count=min_count
    )
    
    # Сохраняем словарь
    save_dictionary(new_dict, dict_file)
    
    # Показываем статистику
    print("\n" + "=" * 60)
    print("ИТОГОВЫЙ СЛОВАРЬ:")
    print(f"Всего записей: {len(new_dict)}")
    
    print("\nПримеры записей:")
    for i, (full, short) in enumerate(list(new_dict.items())[:10], 1):
        print(f"{i:2d}. '{full[:40]}...' → '{short}'")
    
    if len(new_dict) > 10:
        print(f"... и ещё {len(new_dict) - 10} записей")
    
    print("\n" + "=" * 60)
    print("КАК ИСПОЛЬЗОВАТЬ:")
    print(f"1. Редактируйте словарь вручную: откройте {dict_file}")
    print(f"2. Используйте скрипт apply_dict.py для применения словаря")
    print(f"   python apply_dict.py Книга1.csv {dict_file}")

if __name__ == "__main__":
    main()
    