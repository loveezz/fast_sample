import os
from decimal import Decimal
from typing import ClassVar

from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel
from sqlalchemy import column, create_engine, select, table
from sqlalchemy.engine import make_url

load_dotenv()
url = make_url(os.environ["DATABASE_URL"])
if url.drivername == "postgresql":
    url = url.set(drivername="postgresql+psycopg")

engine = create_engine(url, pool_pre_ping=True)
app = FastAPI()


class Item(BaseModel):
    # Укажите имя существующей таблицы и нужные столбцы.
    table_name: ClassVar[str] = "products"

    sku: str
    name: str
    price: Decimal
    stock: int


# SQLAlchemy берёт имена столбцов из модели, без повторного описания полей.
items = table(Item.table_name, *(column(name) for name in Item.model_fields))


@app.get("/items")
def get_items() -> list[Item]:
    with engine.connect() as connection:
        rows = connection.execute(select(items)).mappings()
        return [Item.model_validate(row) for row in rows]
