import argparse
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import psycopg
from openpyxl import load_workbook
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from catalog import (
    CONFIG,
    EXTRA,
    FIELDS,
    LABELS,
    SELECT,
    TYPES,
    URL,
    connect,
    identifiers,
)


def convert(value, kind):
    if value is None or isinstance(value, bool) or not str(value).strip():
        raise ValueError("пустое или недопустимое значение")
    if kind == "text":
        return str(value).strip()
    if kind == "date":
        if isinstance(value, datetime):
            return value.date()
        return date.fromisoformat(str(value))
    number = Decimal(str(value).strip().replace(",", "."))
    if not number.is_finite() or number < 0:
        raise ValueError("ожидается неотрицательное число")
    if kind == "integer":
        if number > 2147483647 or number != int(number):
            raise ValueError("ожидается целое число в диапазоне integer")
        return int(number)
    if number >= 10**10 or number != number.quantize(Decimal("0.01")):
        raise ValueError("ожидается число формата numeric(12,2)")
    return number


def read_files(paths):
    records = {}
    for path in paths:
        book = load_workbook(path, read_only=True)
        try:
            sheets = [book[CONFIG["sheet"]]] if "sheet" in CONFIG else book.worksheets
            for sheet in sheets:
                source = f"{path} / {sheet.title}"
                rows = sheet.iter_rows(min_row=CONFIG["header"])
                header = [
                    str(cell.value).strip() if cell.value is not None else ""
                    for cell in next(rows, ())
                ]
                if set(header) != set(LABELS.values()) or len(header) != len(LABELS):
                    raise ValueError(
                        f"{source}: получены {header}, ожидаются {list(LABELS.values())}"
                    )
                positions = [header.index(label) for label in LABELS.values()]
                count = 0
                for n, row in enumerate(rows, CONFIG["header"] + 1):
                    if all(cell.value is None for cell in row):
                        continue
                    values = []
                    for key, index in zip(FIELDS, positions):
                        cell = row[index]
                        try:
                            if cell.data_type in ("f", "e"):
                                raise ValueError(
                                    "замените формулу или ошибку значением"
                                )
                            values.append(convert(cell.value, FIELDS[key]))
                        except (ValueError, InvalidOperation) as error:
                            raise ValueError(
                                f"{source}, строка {n}, {LABELS[key]}: {error}"
                            ) from error
                    sku = values[0]
                    if sku in records:
                        raise ValueError(f"{source}, строка {n}: повтор артикула {sku}")
                    records[sku] = tuple(values)
                    count += 1
                print(f"{source}: {count}")
        finally:
            book.close()
    if not records:
        raise ValueError("Нет данных")
    return records


def ensure_database():
    name = conninfo_to_dict(URL).get("dbname")
    if not name or len(name.encode()) > 63:
        raise ValueError("Проверьте имя БД в DATABASE_URL")
    with psycopg.connect(URL, dbname="postgres", autocommit=True) as db:
        if not db.execute(
            "SELECT 1 FROM pg_database WHERE datname=%s", (name,)
        ).fetchone():
            db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


def save(records):
    # Имена экранируются, SQL-типы берутся только из фиксированного списка.
    extra = sql.SQL("").join(
        sql.SQL(", {} {} NOT NULL").format(
            sql.Identifier(key), sql.SQL(TYPES[FIELDS[key]])
        )
        for key in EXTRA
    )
    columns = ["sku", "name", "category_id", "price", "stock", *EXTRA]
    insert = sql.SQL("""
        INSERT INTO products ({}) VALUES ({})
        ON CONFLICT (sku) DO UPDATE SET ({}) = ({})
    """).format(
        identifiers(columns),
        sql.SQL(", ").join([sql.Placeholder()] * len(columns)),
        identifiers(columns[1:]),
        sql.SQL(", ").join(sql.Identifier("excluded", k) for k in columns[1:]),
    )
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS categories (
            id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name text NOT NULL UNIQUE)""")
        db.execute(
            sql.SQL("""CREATE TABLE IF NOT EXISTS products (
            sku text PRIMARY KEY, name text NOT NULL,
            category_id integer NOT NULL REFERENCES categories(id),
            price numeric(12,2) NOT NULL CHECK (price >= 0),
            stock integer NOT NULL CHECK (stock >= 0) {})""").format(extra)
        )
        groups = sorted({row[2] for row in records.values()})
        db.execute(
            "INSERT INTO categories(name) SELECT unnest(%s::text[]) ON CONFLICT DO NOTHING",
            (groups,),
        )
        ids = dict(db.execute("SELECT name,id FROM categories"))
        with db.cursor() as cur:
            cur.executemany(
                insert,
                [
                    (sku, name, ids[group], *rest)
                    for sku, name, group, *rest in records.values()
                ],
            )
        # Сверка всех полей до COMMIT. Исключение откатывает весь пакет.
        actual = {
            row[0]: row
            for row in db.execute(
                SELECT + sql.SQL(" WHERE p.sku = ANY(%s)"), (list(records),)
            )
        }
        if records != actual:
            raise ValueError("Данные после записи отличаются от Excel")
    print(f"Записано и проверено: {len(actual)} из {len(records)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--check", action="store_true", help="только проверить Excel")
    parser.add_argument(
        "--existing", action="store_true", help="пропустить создание БД"
    )
    args = parser.parse_args()
    records = read_files(args.files)
    if not args.check:
        if not args.existing:
            ensure_database()
        save(records)
