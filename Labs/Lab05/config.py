"""Налаштування варіанта ЛР №5.

Номер 25 у списку групи відповідає варіанту 10 таблиці методички
(VARIANT_NUMBER = 10 у shared/student.py).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class VariantSettings:
    """Предметна сфера, одиниці показників і поріг відбору T."""

    variant: int
    domain: str
    unit: str
    x_label: str
    y_label: str
    threshold: int


VARIANTS = {
    10: VariantSettings(
        variant=10,
        domain="Енергоспоживання",
        unit="добове спостереження будівлі",
        x_label="Кількість активних приладів",
        y_label="Споживання, кВт·год",
        threshold=20,
    ),
}


def get_settings(variant: object) -> VariantSettings:
    """Повернути налаштування для свого варіанта або повідомити про помилку."""
    if type(variant) is not int or variant not in VARIANTS:
        raise ValueError(
            f"налаштування для варіанта {variant!r} не задано; "
            f"реалізовано варіант(и): {', '.join(map(str, VARIANTS))}"
        )
    return VARIANTS[variant]
