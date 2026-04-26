import pandas as pd
from datetime import datetime
from pathlib import Path
import sys
import os

# Словарь: русское название месяца → номер
MONTH_NAMES = {
  'январь': 1, 'февраль': 2, 'март': 3, 'апрель': 4,
  'май': 5, 'июнь': 6, 'июль': 7, 'август': 8,
  'сентябрь': 9, 'октябрь': 10, 'ноябрь': 11, 'декабрь': 12,
}

def parse_weather_journal(filepath, year, month):
  """
  Разбирает один .xls-файл погодного дневника за конкретный год/месяц.
  Возвращает DataFrame с колонками:
  timestamp, temperature, pressure, cloudiness, precipitation,
  wind_direction, wind_speed, period
  """
  # Используем calamine для надёжного чтения .xls
  df_raw = pd.read_excel(filepath, header=None, dtype=str, engine='calamine')

  records = []
  i = 0
  # Идём с шагом 4: строка с числом (ночь), строка "ночь", строка с числом (день), строка "день"
  while i + 3 < len(df_raw):
    row_night_num = df_raw.iloc[i]
    row_night_label = df_raw.iloc[i + 1]
    row_day_num = df_raw.iloc[i + 2]
    row_day_label = df_raw.iloc[i + 3]

    # Проверяем, что первая ячейка — число, а метки — 'ночь' и 'день'
    try:
      day = int(str(row_night_num.iloc[0]).strip())
    except (ValueError, TypeError):
      i += 1
      continue

    if (str(row_night_label.iloc[0]).strip().lower() != 'ночь' or
        str(row_day_label.iloc[0]).strip().lower() != 'день'):
      i += 1
      continue

    # --- Ночь ---
    temp_night = pd.to_numeric(row_night_num.iloc[1], errors='coerce')
    press_night = pd.to_numeric(row_night_num.iloc[2], errors='coerce')
    cloud_night = pd.to_numeric(row_night_num.iloc[3], errors='coerce') if pd.notna(row_night_num.iloc[3]) else None
    precip_night = str(row_night_num.iloc[4]).strip() if pd.notna(row_night_num.iloc[4]) and row_night_num.iloc[4] != '' else None
    wind_str_night = str(row_night_label.iloc[5]).strip() if pd.notna(row_night_label.iloc[5]) else ''

    w_dir_night, w_speed_night = (None, None)
    if ',' in wind_str_night:
      parts = wind_str_night.split(',')
      w_dir_night = parts[0].strip() if parts[0].strip() else None
      try:
        w_speed_night = int(parts[1].strip())
      except (ValueError, TypeError):
        pass

    # --- День ---
    temp_day = pd.to_numeric(row_day_num.iloc[1], errors='coerce')
    press_day = pd.to_numeric(row_day_num.iloc[2], errors='coerce')
    cloud_day = pd.to_numeric(row_day_num.iloc[3], errors='coerce') if pd.notna(row_day_num.iloc[3]) else None
    precip_day = str(row_day_num.iloc[4]).strip() if pd.notna(row_day_num.iloc[4]) and row_day_num.iloc[4] != '' else None
    wind_str_day = str(row_day_label.iloc[5]).strip() if pd.notna(row_day_label.iloc[5]) else ''

    w_dir_day, w_speed_day = (None, None)
    if ',' in wind_str_day:
      parts = wind_str_day.split(',')
      w_dir_day = parts[0].strip() if parts[0].strip() else None
      try:
        w_speed_day = int(parts[1].strip())
      except (ValueError, TypeError):
        pass

    # Добавляем обе записи
    records.append({
      'timestamp': datetime(year, month, day, 0, 0, 0),
      'temperature': temp_night,
      'pressure': press_night,
      'cloudiness': cloud_night,
      'precipitation': precip_night,
      'wind_direction': w_dir_night,
      'wind_speed': w_speed_night,
      'period': 'night'
    })
    records.append({
      'timestamp': datetime(year, month, day, 12, 0, 0),
      'temperature': temp_day,
      'pressure': press_day,
      'cloudiness': cloud_day,
      'precipitation': precip_day,
      'wind_direction': w_dir_day,
      'wind_speed': w_speed_day,
      'period': 'day'
    })

    i += 4   # переходим к следующей четвёрке строк

  return pd.DataFrame(records)


def process_archive(archive_root: str, output_csv: str = 'weather_all.csv'):
  """
  Обходит все папки архива и собирает данные в один DataFrame.
  archive_root — корень, например '/home/user/weather_archive'
  output_csv   — имя итогового CSV-файла
  """
  all_data = []
  archive_path = Path(archive_root)

  # Перебираем папки внутри корня (ожидаем, что имя — год)
  for year_dir in archive_path.iterdir():
    if not year_dir.is_dir():
      continue
    try:
      year = int(year_dir.name)   # имя папки должно быть числом (год)
    except ValueError:
      print(f"Пропускаем папку с нечисловым именем: {year_dir}")
      continue

    # Внутри папки года ищем файлы .xls / .xlsx
    for file_path in year_dir.glob('*'):
      if file_path.suffix.lower() not in ('.xls', '.xlsx'):
        continue

      # Из имени файла извлекаем название месяца (без цифр)
      name_no_ext = file_path.stem   # например "Январь2015"
      # Отделяем русские буквы от цифр
      month_str = ''.join([ch for ch in name_no_ext if ch.isalpha()]).lower()
      if month_str not in MONTH_NAMES:
        print(f"Не удалось определить месяц в файле: {file_path}")
        continue
      month = MONTH_NAMES[month_str]

      print(f'Обрабатываю: год={year}, месяц={month:02d}, файл={file_path.name}')
      try:
        df = parse_weather_journal(file_path, year, month)
        all_data.append(df)
      except Exception as e:
        print(f'Ошибка при обработке {file_path}: {e}')
        continue

  if not all_data:
    print("Нет данных для сохранения.")
    return

  final_df = pd.concat(all_data, ignore_index=True)
  final_df.sort_values('timestamp', inplace=True)
  final_df.to_csv(output_csv, index=False, encoding='utf-8')
  print(f'Готово! Всего записей: {len(final_df)}. Сохранено в {output_csv}')


if __name__ == '__main__':
  if len(sys.argv) < 2:
    print('Использование: python convert_weather.py <путь_к_архиву> [выходной_CSV]')
    sys.exit(1)

  archive_dir = sys.argv[1]
  out_file = sys.argv[2] if len(sys.argv) > 2 else 'weather_all.csv'
  process_archive(archive_dir, out_file)