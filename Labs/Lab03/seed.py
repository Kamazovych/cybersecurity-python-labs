"""Початкове заповнення бази з data/seed.json.

Запуск із кореня репозиторію:
    python -m Labs.Lab03.seed
"""

import json
import logging
import sqlite3
from contextlib import closing
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from Labs.Lab03 import config
from Labs.Lab03.database import get_connection, initialize_database
from Labs.Lab03.schemas import RecordCreate

logger = logging.getLogger(__name__)

SEED_PATH = Path(__file__).resolve().parent / "data" / "seed.json"


class SeedCategory(BaseModel):
    """Категорія з початкового файла; id задається явно."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    id: int = Field(gt=0)
    name: str = Field(min_length=2, max_length=40)


class SeedData(BaseModel):
    """Структура seed.json: три категорії та вісім записів."""

    model_config = ConfigDict(extra="forbid")

    categories: list[SeedCategory] = Field(
        min_length=config.SEED_CATEGORY_COUNT, max_length=config.SEED_CATEGORY_COUNT
    )
    records: list[RecordCreate] = Field(
        min_length=config.SEED_RECORD_COUNT, max_length=config.SEED_RECORD_COUNT
    )


def load_seed(path: Path = SEED_PATH) -> SeedData:
    """Прочитати й перевірити початкові дані."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    data = SeedData.model_validate(raw)

    category_ids = [category.id for category in data.categories]
    names = [category.name for category in data.categories]
    codes = [record.code for record in data.records]
    if len(set(category_ids)) != len(category_ids) or len(set(names)) != len(names):
        raise ValueError("id і назви категорій мають бути унікальними")
    if len(set(codes)) != len(codes):
        raise ValueError("code записів мають бути унікальними")
    unknown = {r.category_id for r in data.records} - set(category_ids)
    if unknown:
        raise ValueError(
            f"записи посилаються на неіснуючі категорії: {sorted(unknown)}"
        )
    return data


def seed_database(path: Path = SEED_PATH) -> bool:
    """Заповнити порожню базу в одній транзакції.

    Повертає False, якщо база вже містить дані: тоді нічого не змінюється.
    """
    initialize_database()
    data = load_seed(path)
    with closing(get_connection()) as conn:
        categories, records = conn.execute(
            "SELECT (SELECT COUNT(*) FROM categories), (SELECT COUNT(*) FROM records)"
        ).fetchone()
        if categories or records:
            logger.info(
                "База вже містить дані (категорій: %d, записів: %d); "
                "повторне заповнення пропущено.",
                categories,
                records,
            )
            return False
        with conn:
            conn.executemany(
                "INSERT INTO categories (id, name) VALUES (?, ?)",
                [(category.id, category.name) for category in data.categories],
            )
            conn.executemany(
                "INSERT INTO records (code, title, category_id, value, status) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (r.code, r.title, r.category_id, r.value, r.status)
                    for r in data.records
                ],
            )
    logger.info(
        "Додано %d категорії та %d записів.", len(data.categories), len(data.records)
    )
    return True


def main() -> int:
    """Точка входу: 0 — успіх або база вже заповнена, 1 — помилка."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        seed_database()
    except (OSError, json.JSONDecodeError, ValidationError, ValueError) as error:
        logger.error("Початкові дані некоректні, базу не змінено: %s", error)
        return 1
    except sqlite3.Error as error:
        logger.error("Помилка бази даних, транзакцію скасовано: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
