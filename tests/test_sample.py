import os
from decimal import Decimal
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql

os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", "postgresql:///sample_test")
os.environ["CATALOG_CONFIG"] = "catalog.toml"
os.environ["APP_USER"] = "reader"
os.environ["APP_PASSWORD"] = "example"

import catalog
from import_data import convert, read_files, save
from main import app

example = catalog.ROOT / "examples/plants.xlsx"


@pytest.mark.parametrize(
    "value,kind",
    [
        (-1, "money"),
        ("1.555", "money"),
        (1.1, "integer"),
        ("", "text"),
        ("NaN", "money"),
    ],
)
def test_bad_value(value, kind):
    with pytest.raises(ValueError):
        convert(value, kind)


def test_excel():
    rows = read_files([example])
    assert len(rows) == 6
    assert rows["PL-005"][3] == Decimal("850.50")
    assert convert("0,25", "money") == Decimal("0.25")
    with pytest.raises(ValueError, match="повтор"):
        read_files([example, example])


def test_login():
    client = TestClient(app)
    assert client.get("/").status_code == 401
    assert client.get("/api/products", auth=("reader", "wrong")).status_code == 401
    assert client.get("/", auth=("reader", "example")).status_code == 200


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="requires PostgreSQL")
def test_catalog(monkeypatch):
    # Изолируем тесты в уникальной схеме, без public в search_path.
    schema = "test_" + uuid4().hex
    with psycopg.connect(catalog.URL, autocommit=True) as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            monkeypatch.setattr(
                catalog,
                "URL",
                psycopg.conninfo.make_conninfo(
                    catalog.URL, options="-csearch_path=" + schema
                ),
            )
            rows = read_files([example])
            save(rows)
            save(rows)
            client = TestClient(app)
            client.auth = ("reader", "example")
            assert client.get("/api/products").json()["total"] == 6
            assert client.get("/api/products?q=фикус&limit=1").json()["total"] == 2
            assert client.get("/api/products?category=Лианы").json()["total"] == 2
            assert client.get("/api/products/unknown").status_code == 404
            bad = dict(rows)
            bad["PL-001"] = ("PL-001", "Новое имя", *rows["PL-001"][2:])
            bad["PL-002"] = (*rows["PL-002"][:4], -1, *rows["PL-002"][5:])
            with pytest.raises(psycopg.errors.CheckViolation):
                save(bad)
            assert (
                client.get("/api/products/PL-001").json()["name"] == rows["PL-001"][1]
            )
        finally:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
