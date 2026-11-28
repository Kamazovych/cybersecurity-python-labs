"""Шар доступу до даних: параметризовані SQL-запити до SQLite.

Модуль не залежить від FastAPI. Очікувані помилки подаються винятками
NotFoundError і ConflictError, які шар API перетворює на коди 404 і 409.
"""

import logging
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from typing import Any

from Labs.Lab03.database import get_connection

logger = logging.getLogger(__name__)

RECORD_SELECT = """
    SELECT r.id, r.code, r.title, r.category_id, r.value, r.status,
           c.name AS category_name
    FROM records AS r
    JOIN categories AS c ON c.id = r.category_id
"""
INSERT_RECORD = """
    INSERT INTO records (code, title, category_id, value, status)
    VALUES (?, ?, ?, ?, ?)
"""


class NotFoundError(Exception):
    """Запис або категорію з указаним id не знайдено."""


class ConflictError(Exception):
    """Порушено унікальність або категорія містить записи."""


def _row_to_record(row: Sequence[Any]) -> dict[str, Any]:
    keys = ("id", "code", "title", "category_id", "value", "status", "category_name")
    return dict(zip(keys, row, strict=True))


def _record_params(data: dict[str, Any]) -> tuple[Any, ...]:
    return (
        data["code"],
        data["title"],
        data["category_id"],
        data["value"],
        data["status"],
    )


def _fetch_record(conn: sqlite3.Connection, record_id: int) -> dict[str, Any] | None:
    row = conn.execute(f"{RECORD_SELECT} WHERE r.id = ?", (record_id,)).fetchone()
    return _row_to_record(row) if row else None


def _require_category(conn: sqlite3.Connection, category_id: int) -> None:
    row = conn.execute(
        "SELECT 1 FROM categories WHERE id = ?", (category_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"Категорію з id {category_id} не знайдено")


# --- Категорії ------------------------------------------------------------


def get_categories() -> list[dict[str, Any]]:
    """Повернути всі категорії за зростанням id."""
    with closing(get_connection()) as conn:
        rows = conn.execute("SELECT id, name FROM categories ORDER BY id").fetchall()
    return [{"id": row[0], "name": row[1]} for row in rows]


def create_category(name: str) -> dict[str, Any]:
    """Створити категорію; дублікат назви — ConflictError."""
    with closing(get_connection()) as conn:
        try:
            with conn:
                cursor = conn.execute(
                    "INSERT INTO categories (name) VALUES (?)", (name,)
                )
        except sqlite3.IntegrityError as error:
            logger.warning("Категорію не створено: %s", error)
            raise ConflictError("Категорія з такою назвою вже існує") from None
    return {"id": cursor.lastrowid, "name": name}


def delete_category(category_id: int) -> None:
    """Видалити порожню категорію."""
    with closing(get_connection()) as conn:
        try:
            with conn:
                _require_category(conn, category_id)
                (count,) = conn.execute(
                    "SELECT COUNT(*) FROM records WHERE category_id = ?",
                    (category_id,),
                ).fetchone()
                if count:
                    raise ConflictError(
                        "Неможливо видалити категорію, оскільки вона містить записи"
                    )
                conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        except sqlite3.IntegrityError as error:
            logger.warning("Категорію %s не видалено: %s", category_id, error)
            raise ConflictError("Категорія пов'язана із записами") from None


# --- Записи ---------------------------------------------------------------


def get_records(
    category_id: int | None = None,
    status: str | None = None,
    min_value: float | None = None,
    q: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Повернути записи з фільтрами (через AND) і поділом на сторінки."""
    conditions: list[str] = []
    params: list[Any] = []
    if category_id is not None:
        conditions.append("r.category_id = ?")
        params.append(category_id)
    if status is not None:
        conditions.append("r.status = ?")
        params.append(status)
    if min_value is not None:
        conditions.append("r.value >= ?")
        params.append(min_value)
    if q is not None:
        conditions.append("instr(r.title, ?) > 0")
        params.append(q)

    query = RECORD_SELECT
    if conditions:
        # Фрагменти умов — лише наперед задані рядки; значення передаються окремо.
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY r.id LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    with closing(get_connection()) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_record(row) for row in rows]


def get_record(record_id: int) -> dict[str, Any] | None:
    """Повернути запис за id або None."""
    with closing(get_connection()) as conn:
        return _fetch_record(conn, record_id)


def create_record(data: dict[str, Any]) -> dict[str, Any]:
    """Створити запис; неіснуюча категорія — NotFoundError, дублікат code — ConflictError."""
    with closing(get_connection()) as conn:
        try:
            with conn:
                _require_category(conn, data["category_id"])
                cursor = conn.execute(INSERT_RECORD, _record_params(data))
                created = _fetch_record(conn, cursor.lastrowid)
        except sqlite3.IntegrityError as error:
            logger.warning("Запис не створено: %s", error)
            raise ConflictError("Запис із таким code вже існує") from None
    return created


def update_record(record_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Повністю замінити змінювані поля запису; id не змінюється."""
    with closing(get_connection()) as conn:
        try:
            with conn:
                if _fetch_record(conn, record_id) is None:
                    raise NotFoundError("Запис не знайдено")
                _require_category(conn, data["category_id"])
                conn.execute(
                    """
                    UPDATE records
                    SET code = ?, title = ?, category_id = ?, value = ?, status = ?
                    WHERE id = ?
                    """,
                    (*_record_params(data), record_id),
                )
                updated = _fetch_record(conn, record_id)
        except sqlite3.IntegrityError as error:
            logger.warning("Запис %s не оновлено: %s", record_id, error)
            raise ConflictError("Запис із таким code вже існує") from None
    return updated


def delete_record(record_id: int) -> None:
    """Видалити запис; відсутній id — NotFoundError."""
    with closing(get_connection()) as conn, conn:
        cursor = conn.execute("DELETE FROM records WHERE id = ?", (record_id,))
        if cursor.rowcount == 0:
            raise NotFoundError("Запис не знайдено")


def bulk_create_records(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Додати пакет записів в одній транзакції: або всі, або жодного."""
    created: list[dict[str, Any]] = []
    # Будь-який виняток усередині `with conn` скасовує всю транзакцію (rollback),
    # тому жоден елемент пакета не зберігається частково.
    with closing(get_connection()) as conn, conn:
        for index, data in enumerate(items):
            position = index + 1
            try:
                _require_category(conn, data["category_id"])
            except NotFoundError:
                raise NotFoundError(
                    f"Елемент пакета №{position}: категорію з id "
                    f"{data['category_id']} не знайдено"
                ) from None
            try:
                cursor = conn.execute(INSERT_RECORD, _record_params(data))
            except sqlite3.IntegrityError as error:
                logger.warning("Пакет скасовано на елементі %s: %s", position, error)
                raise ConflictError(
                    f"Елемент пакета №{position}: запис із code {data['code']!r} вже існує"
                ) from None
            created.append(_fetch_record(conn, cursor.lastrowid))
    return created
