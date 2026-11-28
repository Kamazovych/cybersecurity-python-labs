"""CLI ЛР №4: перегляд запису CVE з NVD і застосування правила варіанта.

Запуск з кореня репозиторію:
    python -m Labs.Lab04.main --cve CVE-2099-10001 --input Labs/Lab04/data/nvd_sample.json
    python -m Labs.Lab04.main --cve CVE-2021-44228
"""

import argparse
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import requests

from Labs.Lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")
MIN_VARIANT = 1
MAX_VARIANT = 15

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2

HTTP_STATUS_HINTS = {
    403: "можливо, перевищено ліміт запитів або ключ недійсний",
    404: "це помилка HTTP, а не порожній результат пошуку CVE",
    429: "перевищено ліміт запитів, повторіть пізніше",
}


class DataSourceError(Exception):
    """Помилка отримання або читання даних із безпечним повідомленням."""


def load_response(path: Path | str) -> Any:
    """Прочитати локальну відповідь NVD із JSON-файла в кодуванні UTF-8."""
    with Path(path).open(encoding="utf-8") as file:
        return json.load(file)


def cve_argument(value: str) -> str:
    """Перевірити повний збіг ідентифікатора з шаблоном CVE-РРРР-NNNN."""
    if CVE_PATTERN.fullmatch(value) is None:
        raise argparse.ArgumentTypeError(
            f"{value!r} не відповідає формату CVE-РРРР-NNNN (наприклад, CVE-2021-44228)"
        )
    return value


def build_parser() -> argparse.ArgumentParser:
    """Створити парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        prog="python -m Labs.Lab04.main",
        description="Перегляд запису CVE з NVD і застосування правила варіанта.",
    )
    parser.add_argument(
        "--cve",
        required=True,
        type=cve_argument,
        help="ідентифікатор CVE, наприклад CVE-2021-44228",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="шлях до локальної відповіді NVD (JSON); мережа тоді не використовується",
    )
    return parser


def is_valid_variant(value: object) -> bool:
    """Перевірити, що номер варіанта — ціле число 1–15 і не bool."""
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and MIN_VARIANT <= value <= MAX_VARIANT
    )


def read_local_response(path: Path) -> Any:
    """Прочитати файл відповіді, перетворивши помилки читання на DataSourceError."""
    try:
        return load_response(path)
    except FileNotFoundError:
        raise DataSourceError(f"файл не знайдено: {path}") from None
    except OSError:
        raise DataSourceError(f"не вдалося прочитати файл: {path}") from None
    except UnicodeDecodeError:
        raise DataSourceError(f"файл {path} не є текстом у кодуванні UTF-8") from None
    except json.JSONDecodeError as error:
        raise DataSourceError(
            f"файл {path} містить некоректний JSON "
            f"(рядок {error.lineno}, стовпець {error.colno})"
        ) from None


def request_remote_response(cve_id: str) -> Any:
    """Отримати відповідь NVD API, перетворивши мережеві помилки на DataSourceError.

    Текст винятків Requests не виводиться: він може містити адресу запиту
    чи інші технічні подробиці.
    """
    try:
        return api_client.fetch_response(cve_id)
    except requests.exceptions.Timeout:
        raise DataSourceError(
            "NVD API не відповів у межах таймауту; повторіть пізніше "
            "або скористайтеся --input"
        ) from None
    except requests.exceptions.ConnectionError:
        raise DataSourceError(
            "не вдалося з'єднатися з NVD API; перевірте мережу "
            "або скористайтеся --input"
        ) from None
    except requests.exceptions.HTTPError as error:
        status = error.response.status_code if error.response is not None else None
        status_text = status if status is not None else "невідомо"
        message = f"NVD API повернув HTTP-помилку зі статусом {status_text}"
        hint = HTTP_STATUS_HINTS.get(status)
        raise DataSourceError(f"{message} ({hint})" if hint else message) from None
    except api_client.UnexpectedStatusError as error:
        raise DataSourceError(
            f"NVD API повернув неочікуваний статус {error.status_code} замість 200"
        ) from None
    except requests.exceptions.JSONDecodeError:
        raise DataSourceError("відповідь NVD API не є коректним JSON") from None
    except requests.exceptions.RequestException:
        raise DataSourceError("запит до NVD API не вдалося виконати") from None


def print_error(message: str) -> None:
    """Вивести пояснення помилки у stderr."""
    print(f"Помилка: {message}", file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    """Запустити утиліту та повернути код завершення.

    0 — звіт сформовано (зокрема not_found чи insufficient_data);
    1 — помилка отримання, читання чи перевірки даних;
    2 — неправильні аргументи або номер варіанта
        (помилки аргументів argparse завершує через SystemExit(2)).
    """
    variant = VARIANT_NUMBER
    if not is_valid_variant(variant):
        print_error(
            "VARIANT_NUMBER у shared/student.py має бути цілим числом "
            f"від {MIN_VARIANT} до {MAX_VARIANT}, отримано {variant!r}"
        )
        return EXIT_USAGE

    args = build_parser().parse_args(argv)

    try:
        if args.input is not None:
            payload = read_local_response(args.input)
        else:
            payload = request_remote_response(args.cve)
        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, variant)
    except DataSourceError as error:
        print_error(str(error))
        return EXIT_FAILURE
    except ValueError as error:
        print_error(f"некоректна структура даних NVD: {error}")
        return EXIT_FAILURE

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
