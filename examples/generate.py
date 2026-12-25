from pathlib import Path

from openpyxl import Workbook

book = Workbook()
sheet = book.active
sheet.title = "Растения"
sheet.append(
    ["Артикул", "Название", "Группа", "Цена", "Остаток", "Высота, см", "Освещение"]
)
for row in [
    ("PL-001", "Монстера Делициоза", "Лианы", 2490, 7, 85, "Рассеянный свет"),
    ("PL-002", "Фикус Эластика", "Деревья", 3190, 3, 110, "Яркий свет"),
    ("PL-003", "Хавортия Купера", "Суккуленты", 590, 18, 12, "Полутень"),
    ("PL-004", "Эпипремнум Марбл Квин", "Лианы", 1290, 0, 40, "Рассеянный свет"),
    ("PL-005", "Крассула Овата", "Суккуленты", 850.50, 15, 25, "Яркий свет"),
    ("PL-006", "Фикус Лирата", "Деревья", 4290, 1, 120, "Яркий свет"),
]:
    sheet.append(row)
for column in "ABCDEFG":
    sheet.column_dimensions[column].width = 28
book.save(Path(__file__).with_name("plants.xlsx"))
