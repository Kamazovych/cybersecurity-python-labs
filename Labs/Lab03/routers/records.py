"""Маршрути для записів (вимірювань використання ресурсів)."""

from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException, Path, Query, status

from Labs.Lab03 import repository
from Labs.Lab03.config import BULK_MAX_ITEMS, BULK_MIN_ITEMS, VALUE_MAX, VALUE_MIN
from Labs.Lab03.schemas import (
    ErrorMessage,
    RecordCreate,
    RecordRead,
    RecordReplace,
    Status,
)

router = APIRouter(prefix="/records", tags=["Записи"])

RecordId = Annotated[int, Path(gt=0, description="Ідентифікатор запису")]

NOT_FOUND = {
    404: {"model": ErrorMessage, "description": "Запис або категорію не знайдено"}
}
CONFLICT = {
    409: {"model": ErrorMessage, "description": "Запис із таким code вже існує"}
}


def _not_found(error: Exception) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, str(error))


def _conflict(error: Exception) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, str(error))


@router.get(
    "",
    response_model=list[RecordRead],
    summary="Список записів із фільтрами",
    description="Фільтри поєднуються через AND; результат відсортовано за id.",
)
def list_records(
    category_id: Annotated[
        int | None, Query(gt=0, description="Лише записи цієї категорії")
    ] = None,
    status_filter: Annotated[
        Status | None, Query(alias="status", description="Лише записи з цим статусом")
    ] = None,
    min_value: Annotated[
        float | None,
        Query(ge=VALUE_MIN, le=VALUE_MAX, description="value >= min_value, %"),
    ] = None,
    q: Annotated[
        str | None,
        Query(min_length=1, max_length=120, description="Підрядок у title"),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Кількість записів")] = 20,
    offset: Annotated[int, Query(ge=0, description="Скільки записів пропустити")] = 0,
) -> list[dict[str, Any]]:
    return repository.get_records(
        category_id, status_filter, min_value, q, limit, offset
    )


@router.post(
    "",
    response_model=RecordRead,
    status_code=status.HTTP_201_CREATED,
    summary="Створити запис",
    responses={**NOT_FOUND, **CONFLICT},
)
def create_record(record: RecordCreate) -> dict[str, Any]:
    try:
        return repository.create_record(record.model_dump())
    except repository.NotFoundError as error:
        raise _not_found(error) from None
    except repository.ConflictError as error:
        raise _conflict(error) from None


@router.post(
    "/bulk",
    response_model=list[RecordRead],
    status_code=status.HTTP_201_CREATED,
    summary="Пакетне створення записів",
    description="Від 1 до 100 записів в одній транзакції: або всі, або жодного.",
    responses={**NOT_FOUND, **CONFLICT},
)
def bulk_create_records(
    records: Annotated[
        list[RecordCreate],
        Body(min_length=BULK_MIN_ITEMS, max_length=BULK_MAX_ITEMS),
    ],
) -> list[dict[str, Any]]:
    try:
        return repository.bulk_create_records([r.model_dump() for r in records])
    except repository.NotFoundError as error:
        raise _not_found(error) from None
    except repository.ConflictError as error:
        raise _conflict(error) from None


@router.get(
    "/{record_id}",
    response_model=RecordRead,
    summary="Отримати запис",
    responses=NOT_FOUND,
)
def get_record(record_id: RecordId) -> dict[str, Any]:
    record = repository.get_record(record_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Запис не знайдено")
    return record


@router.put(
    "/{record_id}",
    response_model=RecordRead,
    summary="Повністю замінити запис",
    responses={**NOT_FOUND, **CONFLICT},
)
def replace_record(record_id: RecordId, record: RecordReplace) -> dict[str, Any]:
    try:
        return repository.update_record(record_id, record.model_dump())
    except repository.NotFoundError as error:
        raise _not_found(error) from None
    except repository.ConflictError as error:
        raise _conflict(error) from None


@router.delete(
    "/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити запис",
    responses=NOT_FOUND,
)
def delete_record(record_id: RecordId) -> None:
    try:
        repository.delete_record(record_id)
    except repository.NotFoundError as error:
        raise _not_found(error) from None
