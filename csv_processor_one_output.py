import tkinter as tk
from tkinter import filedialog, messagebox, ttk, scrolledtext
import pandas as pd
import json
import os
import sys
import subprocess

# ------------------------------------------------------------
#                      ЯДРО ОБРАБОТКИ
# ------------------------------------------------------------
def detect_file_format(df):
    """Определяет тип файла по первым строкам и колонкам"""
    if 'TEXTBOX4' in df.columns and 'TEXTBOX5' in df.columns:
        return 'simple'
    first_row = df.iloc[0].astype(str).tolist()
    if any('Обозначение кабеля' in str(x) for x in first_row):
        return 'table1'
    return 'unknown'

def convert_table1_to_simple(df):
    """
    Преобразует Таблица1.csv в структуру Книга1.csv.
    TEXTBOX7 всегда пустой (длина не переносится).
    """
    data_rows = []
    for i in range(3, len(df)):
        row = df.iloc[i]
        if pd.isna(row[0]) or str(row[0]).strip() == '':
            continue
        
        textbox1 = str(row[0]) if not pd.isna(row[0]) else ''
        textbox4 = str(row[1]) if not pd.isna(row[1]) else ''
        textbox5 = str(row[2]) if not pd.isna(row[2]) else ''
        
        mark = str(row[4]) if not pd.isna(row[4]) and row[4] != '-----' else ''
        section = str(row[5]) if not pd.isna(row[5]) and row[5] != '-----' else ''
        if mark and section:
            textbox6 = f"{mark} {section}"
        elif mark:
            textbox6 = mark
        else:
            textbox6 = ''
        
        textbox7 = ''  # всегда пусто
        
        data_rows.append({
            'TEXTBOX1': textbox1,
            'TEXTBOX4': textbox4,
            'TEXTBOX5': textbox5,
            'TEXTBOX6': textbox6,
            'TEXTBOX7': textbox7
        })
    
    return pd.DataFrame(data_rows)

def process_single_file(file_path, dict_data, object_id):
    """
    Обрабатывает ОДИН файл, возвращает:
    - success (bool)
    - df_result (DataFrame) – обработанный и дублированный
    - format_info (str)
    - orig_rows (int)
    - new_rows (int)
    - changes (int)
    - error_msg (str) – если ошибка
    """
    try:
        df_raw = pd.read_csv(file_path, sep=';', encoding='windows-1251', header=None, dtype=str)
        fmt = detect_file_format(df_raw)
        
        if fmt == 'simple':
            df = pd.read_csv(file_path, sep=';', encoding='windows-1251')
            original_df = df.copy()
            format_info = "простой (TEXTBOX4,TEXTBOX5)"
        elif fmt == 'table1':
            df = convert_table1_to_simple(df_raw)
            original_df = df.copy()
            format_info = "Таблица1.csv (конвертирован, TEXTBOX7 пустой)"
        else:
            return False, None, "неизвестный формат", 0, 0, 0, f"Неизвестный формат файла: {os.path.basename(file_path)}"
        
        # Применяем замены
        def apply_replacements(text):
            if pd.isna(text):
                return text
            result = str(text)
            for full_phrase, short_version in sorted(dict_data.items(),
                                                    key=lambda x: len(x[0]),
                                                    reverse=True):
                if full_phrase in result:
                    result = result.replace(full_phrase, short_version)
            return result
        
        changes = 0
        for col in ['TEXTBOX4', 'TEXTBOX5']:
            if col in df.columns:
                for i in range(len(df)):
                    old = original_df.at[i, col]
                    new = apply_replacements(old)
                    if str(old) != str(new):
                        changes += 1
                        df.at[i, col] = new
        
        # Дублируем строки с перестановкой TEXTBOX4/TEXTBOX5
        all_rows = []
        for i in range(len(df)):
            row1 = df.iloc[i].copy()
            all_rows.append(row1)
            
            row2 = df.iloc[i].copy()
            if 'TEXTBOX4' in df.columns and 'TEXTBOX5' in df.columns:
                temp = row2['TEXTBOX4']
                row2['TEXTBOX4'] = row2['TEXTBOX5']
                row2['TEXTBOX5'] = temp
            all_rows.append(row2)
        
        result_df = pd.DataFrame(all_rows, columns=df.columns)
        
        # ----- ВСТАВКА ID В КОЛОНКУ TEXTBOX7 -----
        if object_id.strip():  # если ID не пустой
            # Убедимся, что колонка TEXTBOX7 существует
            if 'TEXTBOX7' not in result_df.columns:
                result_df['TEXTBOX7'] = ''
            # Заполняем ID во всех строках
            result_df['TEXTBOX7'] = object_id.strip()
        # Если ID пустой, оставляем колонку как есть (или она уже есть/отсутствует)
        
        return True, result_df, format_info, len(original_df), len(result_df), changes, ""
        
    except Exception as e:
        import traceback
        return False, None, "", 0, 0, 0, f"{str(e)}\n{traceback.format_exc()}"

def find_default_dict_file():
    """Найти файл dict.json в папке программы (по умолчанию)"""
    if os.path.exists('dict.json'):
        return 'dict.json'
    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))
    dict_path = os.path.join(base_path, 'dict.json')
    return dict_path if os.path.exists(dict_path) else None

# ------------------------------------------------------------
#                      ГРАФИЧЕСКИЙ ИНТЕРФЕЙС
# ------------------------------------------------------------
class CSVProcessorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("CSV Processor v3.4 — ID в TEXTBOX7")
        self.root.geometry("750x750")
        self.center_window(750, 750)
        
        self.dict_file = None       # путь к текущему словарю
        self.dict_data = None       # данные словаря
        self.file_list = []         # список выбранных файлов (полные пути)
        self.object_id = tk.StringVar()  # ID объекта
        
        self.setup_styles()
        self.setup_ui()
        
        # Автоматически загружаем словарь по умолчанию (если есть)
        self.load_default_dict()
    
    def center_window(self, width, height):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - width) // 2
        y = (sh - height) // 2
        self.root.geometry(f"{width}x{height}+{x}+{y}")
    
    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        self.root.configure(bg='#f0f0f0')
    
    # ---------- Управление словарём ----------
    def load_default_dict(self):
        """Загрузить словарь по умолчанию (dict.json в папке программы)"""
        default_path = find_default_dict_file()
        if default_path:
            self.load_dict_from_file(default_path)
        else:
            self.dict_file = None
            self.dict_data = None
            self.update_dict_ui()
    
    def load_dict_from_file(self, file_path):
        """Загрузить словарь из указанного JSON-файла"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.dict_file = file_path
            self.dict_data = data
            self.update_dict_ui()
            return True
        except Exception as e:
            messagebox.showerror("Ошибка загрузки словаря",
                                 f"Не удалось загрузить файл:\n{file_path}\n\n{str(e)}")
            return False
    
    def update_dict_ui(self):
        """Обновить отображение статуса и пути словаря"""
        if self.dict_data is not None and self.dict_file:
            count = len(self.dict_data)
            filename = os.path.basename(self.dict_file)
            folder = os.path.dirname(self.dict_file)
            self.dict_status_label.config(
                text=f"✓ Словарь: {filename} ({count} записей)",
                foreground='green'
            )
            self.dict_path_label.config(
                text=f"📁 {folder}",
                foreground='gray'
            )
        else:
            self.dict_status_label.config(
                text="✗ Словарь не загружен",
                foreground='red'
            )
            self.dict_path_label.config(
                text="",
                foreground='gray'
            )
        self.update_process_button_state()
    
    def choose_dict_file(self):
        """Открыть диалог выбора JSON-файла словаря"""
        file_path = filedialog.askopenfilename(
            title="Выберите файл словаря (JSON)",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if file_path:
            self.load_dict_from_file(file_path)
    
    def reset_to_default_dict(self):
        """Сбросить словарь к dict.json в папке программы"""
        self.load_default_dict()
        if not self.dict_data:
            messagebox.showinfo("Словарь не найден",
                                "Файл dict.json не найден в папке программы.\n"
                                "Выберите словарь вручную или поместите dict.json в папку.")
    
    def open_dict_for_edit(self):
        """Открыть текущий словарь в текстовом редакторе для просмотра/редактирования."""
        if self.dict_file and os.path.exists(self.dict_file):
            file_to_open = self.dict_file
        else:
            # Если словарь не загружен или файл удалён — спросить, что делать
            answer = messagebox.askyesnocancel(
                "Словарь не выбран",
                "Файл словаря не выбран или не существует.\n\n"
                "• Нажмите «Да» → выбрать существующий JSON-файл\n"
                "• Нажмите «Нет» → создать новый словарь (dict_new.json) с примером\n"
                "• Нажмите «Отмена» → отменить"
            )
            if answer is True:
                # Выбрать файл
                f = filedialog.askopenfilename(
                    title="Выберите файл словаря",
                    filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
                )
                if f:
                    self.load_dict_from_file(f)
                    file_to_open = f
                else:
                    return
            elif answer is False:
                # Создать новый файл с примером
                example_dict = {
                    "Щит автоматики. ЩА.": "ЩА",
                    "Шкаф управления котлом": "ШУК",
                    "Сигнализация затвора": "Сиг.зат."
                }
                new_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dict_new.json")
                try:
                    with open(new_path, 'w', encoding='utf-8') as f:
                        json.dump(example_dict, f, ensure_ascii=False, indent=2)
                    self.load_dict_from_file(new_path)
                    file_to_open = new_path
                    messagebox.showinfo("Создан новый словарь", f"Файл создан:\n{new_path}")
                except Exception as e:
                    messagebox.showerror("Ошибка", f"Не удалось создать файл:\n{str(e)}")
                    return
            else:
                return

        # Открываем файл в стандартном приложении
        try:
            if sys.platform == 'win32':
                os.startfile(file_to_open)
            elif sys.platform == 'darwin':
                subprocess.run(['open', file_to_open])
            else:
                subprocess.run(['xdg-open', file_to_open])
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось открыть файл:\n{str(e)}")
    
    # ---------- Управление файлами ----------
    def add_files(self):
        """Открыть диалог выбора нескольких файлов"""
        files = filedialog.askopenfilenames(
            title="Выберите CSV файлы для обработки",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if files:
            added = 0
            for f in files:
                if f not in self.file_list:
                    self.file_list.append(f)
                    self.file_listbox.insert(tk.END, os.path.basename(f))
                    added += 1
            if added > 0:
                self.count_label.config(text=f"Выбрано файлов: {len(self.file_list)}")
                self.clear_btn.config(state='normal')
                self.update_process_button_state()
    
    def clear_files(self):
        """Очистить список файлов"""
        self.file_list.clear()
        self.file_listbox.delete(0, tk.END)
        self.count_label.config(text="Выбрано файлов: 0")
        self.clear_btn.config(state='disabled')
        self.update_process_button_state()
        self.status_var.set("Готов к работе")
        self.progress_var.set(0)
    
    def update_process_button_state(self):
        """Активировать/деактивировать кнопку обработки в зависимости от наличия словаря и файлов"""
        if self.dict_data and self.file_list:
            self.process_btn.config(state='normal')
        else:
            self.process_btn.config(state='disabled')
    
    # ---------- Обработка ----------
    def process_files(self):
        """Обработать все файлы и сохранить общий результат"""
        if not self.file_list:
            messagebox.showerror("Ошибка", "Нет файлов для обработки!")
            return
        if not self.dict_data:
            messagebox.showerror("Ошибка", "Словарь не загружен!")
            return
        
        # Спросить, куда сохранить результат
        output_file = filedialog.asksaveasfilename(
            title="Сохранить итоговый файл как",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile="result.csv"
        )
        if not output_file:
            return  # пользователь отменил сохранение
        
        # Деактивируем интерфейс
        self.process_btn.config(state='disabled')
        self.add_files_btn.config(state='disabled')
        self.clear_btn.config(state='disabled')
        self.choose_dict_btn.config(state='disabled')
        self.reset_dict_btn.config(state='disabled')
        self.edit_dict_btn.config(state='disabled')
        self.id_entry.config(state='disabled')
        
        total_files = len(self.file_list)
        all_dfs = []
        total_orig = 0
        total_new = 0
        total_changes = 0
        success_count = 0
        fail_count = 0
        errors = []
        
        object_id = self.object_id.get()  # получаем введённый ID
        
        for idx, file_path in enumerate(self.file_list, start=1):
            file_name = os.path.basename(file_path)
            self.status_var.set(f"⏳ Обработка {idx}/{total_files}: {file_name}")
            self.progress_var.set((idx - 1) / total_files * 100)
            self.root.update()
            
            success, df_res, fmt, orig, new, changes, err = process_single_file(
                file_path, self.dict_data, object_id
            )
            
            if success:
                all_dfs.append(df_res)
                total_orig += orig
                total_new += new
                total_changes += changes
                success_count += 1
            else:
                fail_count += 1
                errors.append(f"{file_name}:\n{err}")
            
            self.progress_var.set(idx / total_files * 100)
            self.root.update()
        
        # Если есть успешные файлы — объединяем и сохраняем
        if all_dfs:
            try:
                final_df = pd.concat(all_dfs, ignore_index=True)
                final_df.to_csv(output_file, sep=';', index=False, encoding='windows-1251')
                
                self.status_var.set(f"✅ Готово. Успешно: {success_count}, ошибок: {fail_count}")
                self.progress_var.set(100)
                self.root.update()
                
                self.show_final_result(
                    output_file,
                    success_count, fail_count,
                    total_orig, total_new, total_changes,
                    errors
                )
            except Exception as e:
                messagebox.showerror("Ошибка сохранения", f"Не удалось сохранить файл:\n{str(e)}")
        else:
            self.status_var.set("❌ Не удалось обработать ни одного файла")
            messagebox.showerror("Ошибка", "Ни один файл не был обработан успешно.")
        
        # Возвращаем интерфейс в активное состояние
        self.process_btn.config(state='normal' if self.dict_data and self.file_list else 'disabled')
        self.add_files_btn.config(state='normal')
        self.clear_btn.config(state='normal' if self.file_list else 'disabled')
        self.choose_dict_btn.config(state='normal')
        self.reset_dict_btn.config(state='normal')
        self.edit_dict_btn.config(state='normal')
        self.id_entry.config(state='normal')
        self.progress_var.set(0)
    
    def show_final_result(self, output_file, success, fail, orig_rows, new_rows, changes, errors):
        """Отобразить окно с общей статистикой"""
        win = tk.Toplevel(self.root)
        win.title("✅ Обработка завершена")
        win.geometry("650x600")
        win.configure(bg='#f0f0f0')
        
        # Центрируем
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        x = (sw - 650)//2
        y = (sh - 600)//2
        win.geometry(f"650x600+{x}+{y}")
        
        tk.Label(win, text="✅ Все файлы обработаны!",
                font=("Arial", 16, "bold"), bg='#f0f0f0', fg='green').pack(pady=(20,10))
        
        # Общая информация
        info_text = f"""
📁 Итоговый файл: {os.path.basename(output_file)}
📂 Сохранён в:   {os.path.dirname(output_file)}

📊 Сводная статистика:
   • Успешно обработано файлов: {success}
   • Файлов с ошибками: {fail}
   • Всего исходных строк: {orig_rows}
   • Всего строк в результате: {new_rows}
   • Всего выполнено замен: {changes}
   • ID объекта: {self.object_id.get() if self.object_id.get() else '(не указан)'}

📝 Примечание:
   • Каждая исходная строка продублирована с перестановкой TEXTBOX4/TEXTBOX5
   • Файлы формата Таблица1.csv автоматически конвертированы
   • Значение ID подставлено в колонку TEXTBOX7 (если ID указан)
"""
        
        text_area = scrolledtext.ScrolledText(win, width=70, height=15,
                                              font=("Arial", 10), bg='white')
        text_area.pack(padx=20, pady=10, fill=tk.BOTH, expand=True)
        text_area.insert(tk.END, info_text)
        text_area.config(state=tk.DISABLED)
        
        # Если были ошибки — покажем их
        if errors:
            tk.Label(win, text="❌ Ошибки при обработке:", 
                    font=("Arial", 11, "bold"), fg='red', bg='#f0f0f0').pack(pady=(10,0))
            err_text = "\n\n".join(errors)
            err_area = scrolledtext.ScrolledText(win, width=70, height=8,
                                                font=("Courier", 9), fg='red')
            err_area.pack(padx=20, pady=10, fill=tk.BOTH, expand=True)
            err_area.insert(tk.END, err_text)
            err_area.config(state=tk.DISABLED)
        
        # Кнопка закрытия
        ttk.Button(win, text="Закрыть", command=win.destroy).pack(pady=(0,20))
        
        # Предложение открыть папку с результатом
        def open_folder():
            try:
                if sys.platform == 'win32':
                    os.startfile(os.path.dirname(output_file))
                elif sys.platform == 'darwin':
                    subprocess.run(['open', os.path.dirname(output_file)])
                else:
                    subprocess.run(['xdg-open', os.path.dirname(output_file)])
            except:
                pass
        
        ttk.Button(win, text="📂 Открыть папку", command=open_folder).pack(pady=(0,20))
    
    # ---------- Построение интерфейса ----------
    def setup_ui(self):
        main_container = ttk.Frame(self.root, padding="15")
        main_container.pack(fill=tk.BOTH, expand=True)
        
        # ----- Заголовок -----
        tk.Label(main_container, text="📁 CSV Processor — подстановка ID в TEXTBOX7",
                font=("Arial", 18, "bold"), bg='#f0f0f0').pack(pady=(0,5))
        tk.Label(main_container, text="Обработка нескольких файлов → один итоговый CSV",
                font=("Arial", 10), bg='#f0f0f0', fg='#666').pack(pady=(0,10))
        
        ttk.Separator(main_container, orient='horizontal').pack(fill=tk.X, pady=5)
        
        # ----- Секция словаря (с кнопками) -----
        dict_frame = ttk.LabelFrame(main_container, text="📖 Словарь сокращений", padding="8")
        dict_frame.pack(fill=tk.X, pady=(0,10))
        
        # Статус и путь
        self.dict_status_label = tk.Label(dict_frame, text="Проверка...",
                                          font=("Arial", 9, "bold"), anchor=tk.W)
        self.dict_status_label.pack(fill=tk.X)
        
        self.dict_path_label = tk.Label(dict_frame, text="", font=("Arial", 8),
                                        anchor=tk.W, fg='gray')
        self.dict_path_label.pack(fill=tk.X, pady=(0,5))
        
        # Кнопки управления словарём
        dict_buttons_frame = ttk.Frame(dict_frame)
        dict_buttons_frame.pack(fill=tk.X)
        
        self.choose_dict_btn = ttk.Button(dict_buttons_frame, text="📂 Выбрать словарь",
                                          command=self.choose_dict_file, width=20)
        self.choose_dict_btn.pack(side=tk.LEFT, padx=(0,5))
        
        self.reset_dict_btn = ttk.Button(dict_buttons_frame, text="🔄 Сбросить (dict.json)",
                                         command=self.reset_to_default_dict, width=24)
        self.reset_dict_btn.pack(side=tk.LEFT, padx=(0,5))
        
        self.edit_dict_btn = ttk.Button(dict_buttons_frame, text="✏️ Редактировать",
                                        command=self.open_dict_for_edit, width=20)
        self.edit_dict_btn.pack(side=tk.LEFT)
        
        # ----- Поле ввода ID -----
        id_frame = ttk.LabelFrame(main_container, text="🆔 ID объекта (будет вставлен в TEXTBOX7)", padding="8")
        id_frame.pack(fill=tk.X, pady=(0,10))
        
        tk.Label(id_frame, text="Введите ID:", font=("Arial", 9)).pack(side=tk.LEFT, padx=(0,5))
        self.id_entry = ttk.Entry(id_frame, textvariable=self.object_id, width=30, font=("Arial", 10))
        self.id_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # ----- Кнопки выбора файлов -----
        select_frame = ttk.Frame(main_container)
        select_frame.pack(fill=tk.X, pady=(0,5))
        
        self.add_files_btn = ttk.Button(select_frame, text="➕ Выбрать CSV файлы",
                                        command=self.add_files, width=22)
        self.add_files_btn.pack(side=tk.LEFT, padx=(0,5))
        
        self.clear_btn = ttk.Button(select_frame, text="🗑 Очистить список",
                                    command=self.clear_files, state='disabled', width=20)
        self.clear_btn.pack(side=tk.LEFT)
        
        # ----- Список выбранных файлов -----
        list_frame = ttk.LabelFrame(main_container, text="📂 Файлы для обработки", padding="8")
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0,10))
        
        listbox_frame = ttk.Frame(list_frame)
        listbox_frame.pack(fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.file_listbox = tk.Listbox(listbox_frame, yscrollcommand=scrollbar.set,
                                       font=("Arial", 9), selectmode=tk.EXTENDED,
                                       height=8, relief=tk.FLAT, borderwidth=1)
        self.file_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.file_listbox.yview)
        
        self.count_label = tk.Label(list_frame, text="Выбрано файлов: 0",
                                    font=("Arial", 8), anchor=tk.W)
        self.count_label.pack(fill=tk.X, pady=(5,0))
        
        # ----- Кнопка запуска обработки -----
        self.process_btn = ttk.Button(main_container, text="🚀 Обработать и сохранить в один файл",
                                      command=self.process_files,
                                      state='disabled', style='Accent.TButton')
        self.process_btn.pack(pady=(10,5))
        
        # ----- Прогресс-бар -----
        progress_frame = ttk.Frame(main_container)
        progress_frame.pack(fill=tk.X, pady=(5,5))
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var,
                                            maximum=100, length=500)
        self.progress_bar.pack(fill=tk.X, pady=(5,5))
        
        self.status_var = tk.StringVar(value="Готов к работе")
        tk.Label(main_container, textvariable=self.status_var,
                font=("Arial", 9), bg='#f0f0f0', anchor=tk.W).pack(fill=tk.X)
        
        # ----- Информация о программе -----
        info_frame = ttk.LabelFrame(main_container, text="ℹ️ Как это работает", padding="8")
        info_frame.pack(fill=tk.X, pady=(10,0))
        
        info_text = (
            "• Выберите ОДИН или НЕСКОЛЬКО CSV-файлов (Книга1.csv / Таблица1.csv)\n"
            "• Словарь можно загрузить автоматически (dict.json) или выбрать вручную\n"
            "• Кнопка «✏️ Редактировать» открывает текущий словарь в текстовом редакторе\n"
            "• Введите ID объекта – он будет подставлен в колонку TEXTBOX7 каждой строки\n"
            "• Каждый файл обрабатывается индивидуально (автоконвертация, сокращения, дублирование строк)\n"
            "• ВСЕ результаты объединяются в один итоговый CSV-файл\n"
            "• По умолчанию сохраняется как result.csv, вы можете выбрать имя и папку"
        )
        tk.Label(info_frame, text=info_text, font=("Arial", 8),
                bg='#f0f0f0', fg='#444', justify=tk.LEFT, anchor=tk.W).pack(fill=tk.X)
        
        # Стиль акцентной кнопки
        style = ttk.Style()
        style.configure('Accent.TButton', font=('Arial', 11, 'bold'))

def main():
    root = tk.Tk()
    try:
        root.iconbitmap(default='icon.ico')
    except:
        pass
    app = CSVProcessorApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
    