# Fast Sample

FastAPI + SQLAlchemy Core + Pydantic. Единственный маршрут приложения `GET /items` возвращает все строки существующей таблицы в формате JSON. Выполняется только чтение.

## Запуск в PowerShell

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

1. В `.env` укажите `DATABASE_URL` для PostgreSQL.
2. В [main.py](main.py) измените только класс `Item`. Задайте имя таблицы в `table_name` и перечислите нужные столбцы с типами. Для столбцов с NULL используйте типы вида `str | None`.

Например, для таблицы книг модель может выглядеть так.

```python
class Item(BaseModel):
    table_name: ClassVar[str] = "books"

    id: int
    title: str
    author: str | None
```

Запустите сервер из папки проекта.

```powershell
.venv\Scripts\python -m uvicorn main:app --reload
```

Откройте [GET /items](http://127.0.0.1:8000/items) или [Swagger UI](http://127.0.0.1:8000/docs). Если таблица пуста, ответ будет `[]`.
