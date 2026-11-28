# Лабораторна робота №3 — FastAPI та SQLite

**Варіант 10 (25 у списку групи): облік навантаження серверних ресурсів.**

Сервіс зберігає вимірювання використання серверних ресурсів. Категорія визначає
ресурс (`cpu`, `memory`, `disk`), `value` — використання у відсотках від 0 до 100
включно (одиниця `percent`), `status` — стан перевірки спостереження (`new`,
`in_progress`, `done`). Навчальний поріг уваги — 80.0 %.

## Встановлення

З кореня репозиторію в активованому віртуальному середовищі (Python 3.10+):

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
```

## База даних і початкові дані

```powershell
python -m Labs.Lab03.database   # створити таблиці за schema.sql
python -m Labs.Lab03.seed       # 3 категорії та 8 записів із data/seed.json
```

Повторний запуск `seed` не змінює непорожню базу. Файл `data/lab3.sqlite3`
створюється програмою і не додається до Git. Щоб почати з чистої бази, видаліть
його та повторіть команди вище.

## Запуск API

```powershell
uvicorn Labs.Lab03.main:app --reload --host 127.0.0.1 --port 8000
```

Swagger UI: http://127.0.0.1:8000/docs, OpenAPI-схема: http://127.0.0.1:8000/openapi.json.

## Маршрути

| Метод і маршрут | Призначення | Успішна відповідь |
|---|---|---|
| `GET /ping` | Перевірка доступності | 200 |
| `GET /student` | Дані з `shared/student.py` | 200 |
| `GET /categories` | Список категорій за id | 200 |
| `POST /categories` | Створення категорії | 201 (409 — дублікат) |
| `DELETE /categories/{category_id}` | Видалення порожньої категорії | 204 (404, 409) |
| `GET /records` | Список із фільтрами `category_id`, `status`, `min_value`, `q`, `limit`, `offset` | 200 |
| `GET /records/{record_id}` | Один запис | 200 (404) |
| `POST /records` | Створення запису | 201 (404, 409) |
| `PUT /records/{record_id}` | Повна заміна змінюваних полів | 200 (404, 409) |
| `DELETE /records/{record_id}` | Видалення запису | 204 (404) |
| `POST /records/bulk` | Пакет 1–100 записів в одній транзакції | 201 (404, 409) |

Некоректні дані або параметри повертають 422.

## Приклади запитів (PowerShell)

```powershell
curl.exe -i "http://127.0.0.1:8000/ping"
curl.exe -i "http://127.0.0.1:8000/records?category_id=1&status=new&limit=5&offset=0"
curl.exe -i -X POST "http://127.0.0.1:8000/records" -H "Content-Type: application/json" `
  -d '{\"code\":\"V10-TEST\",\"title\":\"Навчальне вимірювання\",\"category_id\":1,\"value\":85.5,\"status\":\"new\"}'
```

Ті самі запити можна виконати в Swagger UI кнопкою **Try it out**.

## Перевірка стилю

```powershell
ruff check Labs/Lab03
ruff format --check Labs/Lab03
```

## Структура

```
Labs/Lab03/
├── main.py          # FastAPI-застосунок, lifespan, /ping, /student
├── config.py        # одиниця вимірювання, поріг, межі value
├── database.py      # з'єднання та виконання schema.sql
├── schema.sql       # готова схема для варіантів 10–12
├── repository.py    # параметризовані SQL-запити й транзакції
├── schemas.py       # Pydantic-моделі
├── seed.py          # початкове заповнення з JSON
├── routers/
│   ├── categories.py
│   └── records.py
└── data/
    └── seed.json    # навчальні дані варіанта 10
```
