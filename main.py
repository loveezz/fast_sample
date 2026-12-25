import os
import secrets
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from psycopg import sql
from psycopg.rows import dict_row

from catalog import CONFIG, LABELS, ROOT, SELECT, connect

basic = HTTPBasic(auto_error=False)
user = os.getenv("APP_USER")
password = os.getenv("APP_PASSWORD")
if bool(user) != bool(password):
    raise RuntimeError("Укажите обе переменные APP_USER и APP_PASSWORD")


def authorize(credentials: Annotated[HTTPBasicCredentials | None, Depends(basic)]):
    """Учебный режим с одной учётной записью для всего каталога."""
    if not user:
        return
    if credentials:
        valid_user = secrets.compare_digest(
            credentials.username.encode(), user.encode()
        )
        valid_password = secrets.compare_digest(
            credentials.password.encode(), password.encode()
        )
        if valid_user and valid_password:
            return
    raise HTTPException(401, "Требуется вход", headers={"WWW-Authenticate": "Basic"})


app = FastAPI(title=CONFIG["title"], dependencies=[Depends(authorize)])


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "index.html")


@app.get("/api/config")
def settings():
    return {"theme": CONFIG, "labels": LABELS}


@app.get("/api/products")
def products(
    q: str = Query("", max_length=120),
    category: str = "",
    limit: int = Query(30, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """Список товаров с поиском, фильтром и постраничной выдачей."""
    # ICU поддерживает поиск по кириллице даже в базе с локалью C.
    where = sql.SQL("""
        WHERE strpos(lower((p.name || ' ' || p.sku) COLLATE "und-x-icu"), lower(%s COLLATE "und-x-icu")) > 0
        AND (%s = '' OR c.name = %s)
    """)
    params = (q.strip(), category, category)
    with connect() as db, db.cursor(row_factory=dict_row) as cur:
        total = cur.execute(
            sql.SQL("SELECT count(*) AS n FROM ({}) t").format(SELECT + where), params
        ).fetchone()["n"]
        items = cur.execute(
            SELECT + where + sql.SQL(" ORDER BY p.sku LIMIT %s OFFSET %s"),
            (*params, limit, offset),
        ).fetchall()
        return {"items": items, "total": total}


@app.get("/api/categories")
def categories():
    with connect() as db:
        return [
            row[0] for row in db.execute("SELECT name FROM categories ORDER BY name")
        ]


@app.get("/api/products/{sku:path}")
def product(sku: str):
    with connect() as db, db.cursor(row_factory=dict_row) as cur:
        item = cur.execute(SELECT + sql.SQL(" WHERE p.sku = %s"), (sku,)).fetchone()
        if item is None:
            raise HTTPException(404, "Артикул не найден")
        return item
