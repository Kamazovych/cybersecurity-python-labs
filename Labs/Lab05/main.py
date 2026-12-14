"""CLI ЛР №5: дві HTML-сторінки → чисті дані, зведення та кореляція.

Запуск з кореня репозиторію:
    python -m Labs.Lab05.main --input-dir Labs/Lab05/data/variant_10 \
        --output-dir Labs/Lab05/results/run_01
"""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from Labs.Lab05 import analysis, config, parsing
from shared.student import VARIANT_NUMBER

PAGE_FILES = ("page_1.html", "page_2.html")
OUTPUT_FILES = ("clean.csv", "rejected.csv", "group_summary.csv", "summary.json")

EXIT_OK = 0
EXIT_FAILURE = 1


class InputError(Exception):
    """Проблема з вхідними файлами або каталогом результатів."""


def build_parser() -> argparse.ArgumentParser:
    """Створити парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        prog="python -m Labs.Lab05.main",
        description="Парсинг HTML-сторінок варіанта та аналіз даних.",
    )
    parser.add_argument(
        "--input-dir",
        required=True,
        type=Path,
        help="каталог із page_1.html і page_2.html",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        type=Path,
        help="новий або порожній каталог для результатів",
    )
    return parser


def read_page(path: Path) -> str:
    """Прочитати HTML-файл у кодуванні UTF-8."""
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise InputError(f"файл не знайдено: {path}") from None
    except UnicodeDecodeError:
        raise InputError(f"файл {path} не є текстом у кодуванні UTF-8") from None
    except OSError as error:
        raise InputError(f"не вдалося прочитати {path}: {error.strerror}") from None


def load_raw_table(input_dir: Path) -> pd.DataFrame:
    """Розібрати page_1.html, потім page_2.html та об'єднати записи."""
    if not input_dir.is_dir():
        raise InputError(f"каталог вхідних даних не знайдено: {input_dir}")
    records = []
    for name in PAGE_FILES:
        records.extend(parsing.parse_page(read_page(input_dir / name), name))
    return analysis.make_raw_table(records)


def check_output_dir(output_dir: Path) -> None:
    """Дозволити лише новий або порожній каталог, щоб нічого не перезаписати."""
    if not output_dir.exists():
        return
    if not output_dir.is_dir():
        raise InputError(f"шлях результатів не є каталогом: {output_dir}")
    if any(output_dir.iterdir()):
        raise InputError(
            f"каталог результатів не порожній: {output_dir}; "
            "виберіть новий каталог, наявні файли не перезаписано"
        )


def write_outputs(
    result: analysis.AnalysisResult, summary_text: str, output_dir: Path
) -> None:
    """Записати чотири вихідні файли (UTF-8, CSV без індексу)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    result.clean.to_csv(
        output_dir / "clean.csv",
        index=False,
        encoding="utf-8",
        date_format="%Y-%m-%d",
    )
    result.rejected.to_csv(output_dir / "rejected.csv", index=False, encoding="utf-8")
    result.group_summary.to_csv(
        output_dir / "group_summary.csv", index=False, encoding="utf-8"
    )
    (output_dir / "summary.json").write_text(summary_text + "\n", encoding="utf-8")


def print_error(message: str) -> None:
    """Вивести пояснення помилки у stderr без трасування."""
    print(f"Помилка: {message}", file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    """Запустити обробку та повернути код завершення (0 — успіх, 1 — помилка)."""
    args = build_parser().parse_args(argv)
    try:
        settings = config.get_settings(VARIANT_NUMBER)
        check_output_dir(args.output_dir)
        raw = load_raw_table(args.input_dir)
        result = analysis.analyze(raw, settings.threshold, settings.variant)
        summary_text = json.dumps(
            result.summary, ensure_ascii=False, indent=2, allow_nan=False
        )
    except (InputError, parsing.PageStructureError) as error:
        print_error(str(error))
        return EXIT_FAILURE
    except analysis.AnalysisError as error:
        print_error(f"помилка обчислення: {error}")
        return EXIT_FAILURE
    except ValueError as error:
        print_error(str(error))
        return EXIT_FAILURE

    try:
        write_outputs(result, summary_text, args.output_dir)
    except OSError as error:
        print_error(
            f"не вдалося записати результати в {args.output_dir} "
            f"({error.strerror or error}); результат неповний"
        )
        return EXIT_FAILURE

    quality = result.summary["quality"]
    print(
        f"Варіант {settings.variant}: {settings.domain}, "
        f"відбір y >= {settings.threshold} ({settings.y_label})"
    )
    print(
        f"Карток: {quality['raw_count']}, відхилено: {quality['rejected_count']}, "
        f"повторів: {quality['duplicate_count']}, чистих: {quality['clean_count']}, "
        f"пропусків y: {quality['missing_y_count']}"
    )
    print(f"Результати записано в {args.output_dir}: {', '.join(OUTPUT_FILES)}")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
