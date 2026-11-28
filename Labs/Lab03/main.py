"""FastAPI-застосунок ЛР №3: облік навантаження серверних ресурсів.

Запуск із кореня репозиторію:
    uvicorn Labs.Lab03.main:app --reload --host 127.0.0.1 --port 8000
"""

import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from Labs.Lab03 import config
from Labs.Lab03.database import initialize_database
from Labs.Lab03.routers import categories, records
from Labs.Lab03.schemas import StudentRead
from shared.student import GROUP_NAME, STUDENT_NAME, VARIANT_NUMBER

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Створити відсутні таблиці під час запуску, не змінюючи наявних даних."""
    initialize_database()
    yield


app = FastAPI(
    title=config.SERVICE_TITLE,
    description=config.SERVICE_DESCRIPTION,
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(categories.router)
app.include_router(records.router)


@app.exception_handler(sqlite3.Error)
async def database_error_handler(
    request: Request, error: sqlite3.Error
) -> JSONResponse:
    """Записати технічну помилку в журнал і повернути клієнту коротке повідомлення."""
    logger.error(
        "Помилка бази даних у %s %s: %s", request.method, request.url.path, error
    )
    return JSONResponse(
        status_code=500, content={"detail": "Внутрішня помилка сервера"}
    )


@app.get("/ping", tags=["Службові"], summary="Перевірка доступності API")
def ping() -> dict[str, str]:
    return {"status": "ok"}


@app.get(
    "/student",
    response_model=StudentRead,
    tags=["Службові"],
    summary="Дані студента",
)
def get_student() -> dict[str, object]:
    return {
        "student_name": STUDENT_NAME,
        "group_name": GROUP_NAME,
        "variant_number": VARIANT_NUMBER,
    }
