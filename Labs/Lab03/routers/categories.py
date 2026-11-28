"""Маршрути для категорій (ресурсів сервера)."""

from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Path, status

from Labs.Lab03 import repository
from Labs.Lab03.schemas import CategoryCreate, CategoryRead, ErrorMessage

router = APIRouter(prefix="/categories", tags=["Категорії"])

CategoryId = Annotated[int, Path(gt=0, description="Ідентифікатор категорії")]


@router.get(
    "",
    response_model=list[CategoryRead],
    summary="Список категорій",
    description="Повертає всі категорії за зростанням id.",
)
def list_categories() -> list[dict[str, Any]]:
    return repository.get_categories()


@router.post(
    "",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
    summary="Створити категорію",
    responses={409: {"model": ErrorMessage, "description": "Назва вже існує"}},
)
def create_category(category: CategoryCreate) -> dict[str, Any]:
    try:
        return repository.create_category(category.name)
    except repository.ConflictError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити порожню категорію",
    responses={
        404: {"model": ErrorMessage, "description": "Категорію не знайдено"},
        409: {"model": ErrorMessage, "description": "Категорія містить записи"},
    },
)
def delete_category(category_id: CategoryId) -> None:
    try:
        repository.delete_category(category_id)
    except repository.NotFoundError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from None
    except repository.ConflictError as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
