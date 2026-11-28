"""Pydantic-моделі запитів і відповідей API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from Labs.Lab03.config import VALUE_MAX, VALUE_MIN

Status = Literal["new", "in_progress", "done"]


class CategoryCreate(BaseModel):
    """Тіло запиту для створення категорії."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(
        min_length=2,
        max_length=40,
        description="Назва ресурсу",
        examples=["network"],
    )


class CategoryRead(BaseModel):
    """Категорія у відповіді API."""

    id: int = Field(gt=0)
    name: str


class RecordCreate(BaseModel):
    """Тіло запиту для створення запису; id задає база даних."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    code: str = Field(min_length=3, max_length=40, examples=["V10-TEST"])
    title: str = Field(min_length=3, max_length=120, examples=["Навчальне вимірювання"])
    category_id: int = Field(gt=0, description="Ідентифікатор категорії")
    value: float = Field(
        ge=VALUE_MIN,
        le=VALUE_MAX,
        allow_inf_nan=False,
        description="Використання ресурсу у відсотках (0–100)",
        examples=[85.5],
    )
    status: Status = Field(description="Стан перевірки спостереження")


class RecordReplace(RecordCreate):
    """Тіло PUT-запиту: усі змінювані поля обов'язкові."""


class RecordRead(RecordCreate):
    """Запис у відповіді API разом з id і назвою категорії."""

    id: int = Field(gt=0)
    category_name: str


class StudentRead(BaseModel):
    """Дані студента з shared/student.py."""

    student_name: str
    group_name: str
    variant_number: int


class ErrorMessage(BaseModel):
    """Тіло відповіді з помилкою 404 або 409."""

    detail: str
