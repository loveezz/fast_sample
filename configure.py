"""Создать новый TOML-профиль по заголовкам Excel."""

import argparse
import json
from pathlib import Path

from openpyxl import load_workbook


def choose(prompt, options):
    for number, name in enumerate(options, 1):
        print(f"{number}. {name}")
    while True:
        answer = input(prompt + " > ").strip()
        if answer.isdecimal() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1]
        print("Введите номер из списка")


def configure(path, output, header):
    book = load_workbook(path, read_only=True)
    try:
        sheet = choose("Лист", book.sheetnames)
        values = next(book[sheet].iter_rows(min_row=header, values_only=True), ())
        names = [str(x).strip() if x is not None else "" for x in values]
    finally:
        book.close()
    if len(names) < 5 or len(names) != len(set(names)) or "" in names:
        raise ValueError("Нужно от пяти уникальных непустых заголовков")

    def quote(value):
        return json.dumps(value, ensure_ascii=False)

    lines = [
        'title = "Мой магазин"',
        'heading = "Каталог"',
        'currency = "₽"',
        'font = "Segoe UI"',
        'accent = "#205944"',
        'background = "#f5f6ef"',
        f"sheet = {quote(sheet)}",
        f"header = {header}",
        "",
        "[columns]",
    ]
    for key, label in zip(
        ("sku", "name", "category", "price", "stock"),
        ("Артикул / уникальный код", "Название", "Категория", "Цена", "Остаток"),
    ):
        name = choose(label, names)
        lines.append(f"{key} = {quote(name)}")
        names.remove(name)
    for i, name in enumerate(names, 1):
        kind = choose(f"Тип для «{name}»", ["text", "integer", "money", "date"])
        lines.extend(
            ["", f"[extra.field_{i}]", f"label = {quote(name)}", f'type = "{kind}"']
        )
    with output.open("x", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")
    print(f"Готово. Укажите CATALOG_CONFIG={output} в .env")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--output", type=Path, default=Path("custom.toml"))
    parser.add_argument("--header", type=int, default=1)
    args = parser.parse_args()
    configure(args.file, args.output, args.header)
