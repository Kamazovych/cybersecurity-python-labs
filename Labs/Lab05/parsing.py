"""Розбір HTML-сторінок: картки спостережень → первинні записи.

Модуль не читає файлів і не перетворює числа: x та y залишаються рядками.
"""

from bs4 import BeautifulSoup, Tag

CONTAINER_SELECTOR = "main#measurements"
CARD_SELECTOR = "article.measurement"
RAW_COLUMNS = (
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
)


class PageStructureError(ValueError):
    """На сторінці немає контейнера спостережень або карток у ньому."""


def _attribute(element: Tag | None, name: str) -> str:
    """Значення атрибута без пробілів по краях; порожній рядок, якщо його немає."""
    if element is None:
        return ""
    value = element.get(name)
    if value is None:
        return ""
    if isinstance(value, list):
        value = " ".join(value)
    return str(value).strip()


def _text(card: Tag, selector: str) -> str:
    """Текст першого елемента всередині картки; порожній рядок, якщо його немає."""
    element = card.select_one(selector)
    if element is None:
        return ""
    return element.get_text(" ", strip=True)


def parse_card(card: Tag, source_file: str, card_index: int) -> dict[str, str | int]:
    """Зібрати поля однієї картки в словник (усі поля — з цієї самої картки)."""
    return {
        "source_file": source_file,
        "card_index": card_index,
        "record_id": _attribute(card, "data-id"),
        "observed_at": _attribute(card.select_one("time"), "datetime"),
        "group": _text(card, ".group"),
        "x": _text(card, ".x"),
        "y": _text(card, ".y"),
    }


def parse_page(html: str, source_file: str) -> list[dict[str, str | int]]:
    """Перетворити текст HTML на список первинних записів.

    Шукаються лише картки article.measurement усередині main#measurements,
    тому службовий текст і числа поза контейнером записами не стають.
    """
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one(CONTAINER_SELECTOR)
    if container is None:
        raise PageStructureError(
            f"{source_file}: не знайдено контейнер {CONTAINER_SELECTOR}"
        )
    cards = container.select(CARD_SELECTOR)
    if not cards:
        raise PageStructureError(
            f"{source_file}: у контейнері {CONTAINER_SELECTOR} немає карток "
            f"{CARD_SELECTOR}"
        )
    return [parse_card(card, source_file, index) for index, card in enumerate(cards, 1)]
