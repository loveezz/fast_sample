import os
import re
import tomllib
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
URL = os.environ["DATABASE_URL"]
with (ROOT / os.getenv("CATALOG_CONFIG", "catalog.toml")).open("rb") as file:
    CONFIG = tomllib.load(file)

TYPES = {"text": "text", "integer": "integer", "money": "numeric(12,2)", "date": "date"}
FIELDS = {
    "sku": "text",
    "name": "text",
    "category": "text",
    "price": "money",
    "stock": "integer",
}
LABELS = {key: CONFIG["columns"][key] for key in FIELDS}
EXTRA = CONFIG.get("extra", {})
for key, field in EXTRA.items():
    if not re.fullmatch("[a-z][a-z0-9_]{0,49}", key) or key in {*FIELDS, "category_id"}:
        raise ValueError(f"Недопустимое имя поля {key}")
    FIELDS[key] = field["type"]
    LABELS[key] = field["label"]
if len(set(LABELS.values())) != len(LABELS):
    raise ValueError("Названия колонок должны быть уникальны")


def connect():
    return psycopg.connect(URL)


def identifiers(names):
    return sql.SQL(", ").join(map(sql.Identifier, names))


SELECT = sql.SQL("""
    SELECT p.sku, p.name, c.name AS category, p.price, p.stock {}
    FROM products p JOIN categories c ON p.category_id = c.id
""").format(
    sql.SQL("").join(sql.SQL(", p.{}").format(sql.Identifier(k)) for k in EXTRA)
)
