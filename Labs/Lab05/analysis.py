"""Очищення первинної таблиці, групові зведення, NumPy-показники та кореляція."""

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from Labs.Lab05.parsing import RAW_COLUMNS

GROUPS = ("group-1", "group-2", "group-3", "group-4")
MISSING_Y_MARKERS = ("", "—")
DATE_PATTERN = r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
MIN_PAIRS = 3
TEXT_COLUMNS = ("source_file", "record_id", "observed_at", "group", "x", "y")
CLEAN_COLUMNS = RAW_COLUMNS
REJECTED_COLUMNS = (*RAW_COLUMNS, "reason")
GROUP_SUMMARY_COLUMNS = (
    "group",
    "rows",
    "known_y",
    "missing_y",
    "mean_y",
    "median_y",
    "above_count",
)


class AnalysisError(ValueError):
    """Даних недостатньо для аналізу або обчислення дало NaN/нескінченність."""


@dataclass(frozen=True)
class CleaningResult:
    """Чиста таблиця, відхилені рядки та показники якості."""

    clean: pd.DataFrame
    rejected: pd.DataFrame
    quality: dict[str, int]


@dataclass(frozen=True)
class AnalysisResult:
    """Усе, що потрібно записати у вихідні файли."""

    clean: pd.DataFrame
    rejected: pd.DataFrame
    group_summary: pd.DataFrame
    summary: dict[str, Any]


def make_raw_table(records: Iterable[Mapping[str, Any]]) -> pd.DataFrame:
    """Скласти первинну таблицю зі словників; відсутні поля стають порожніми рядками."""
    raw = pd.DataFrame(list(records), columns=list(RAW_COLUMNS))
    for column in TEXT_COLUMNS:
        raw[column] = raw[column].fillna("").astype(str).str.strip()
    return raw


def to_number(text: pd.Series) -> pd.Series:
    """Рядки з десятковою комою або крапкою → float; некоректний текст → NaN."""
    normalized = text.str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(normalized, errors="coerce").astype(float)


def _is_valid_number(numbers: pd.Series) -> pd.Series:
    """Скінченне невід'ємне число (NaN і нескінченність не проходять)."""
    return pd.Series(np.isfinite(numbers), index=numbers.index) & numbers.ge(0)


def rejection_reasons(raw: pd.DataFrame) -> pd.Series:
    """Для кожного рядка — перша конкретна причина відхилення або порожній рядок.

    Порядок перевірок відповідає розділу 3.3: record_id, observed_at, group,
    потім x і y. Пропуск y ("" або "—") причиною не є.
    """
    record_id = raw["record_id"]
    observed_at = raw["observed_at"]
    group = raw["group"]
    x_text = raw["x"]
    y_text = raw["y"]

    has_date_format = observed_at.str.fullmatch(DATE_PATTERN)
    dates = pd.to_datetime(
        observed_at.where(has_date_format), format="%Y-%m-%d", errors="coerce"
    )
    y_missing = y_text.isin(MISSING_Y_MARKERS)

    checks = [
        (record_id.eq(""), "порожній record_id"),
        (observed_at.eq(""), "відсутня дата observed_at"),
        (
            dates.isna(),
            "observed_at не є реальною датою у форматі YYYY-MM-DD: " + observed_at,
        ),
        (group.eq(""), "відсутня група group"),
        (~group.isin(GROUPS), "невідома група: " + group),
        (x_text.eq(""), "відсутнє обов'язкове значення x"),
        (
            ~_is_valid_number(to_number(x_text)),
            "x не є скінченним невід'ємним числом: " + x_text,
        ),
        (
            ~y_missing & ~_is_valid_number(to_number(y_text)),
            "y не є скінченним невід'ємним числом або пропуском: " + y_text,
        ),
    ]
    reasons = pd.Series("", index=raw.index, dtype=object)
    # Перевірки накладаються у зворотному порядку: перша з них має пріоритет.
    for failed, reason in reversed(checks):
        reasons = reasons.mask(failed, reason)
    return reasons


def clean_table(raw: pd.DataFrame) -> CleaningResult:
    """Відхилити непридатні рядки, перетворити типи та прибрати дублікати.

    Порядок рядків raw має бути порядком карток: page_1.html, потім page_2.html.
    """
    reasons = rejection_reasons(raw)
    valid = reasons.eq("")

    rejected = raw.loc[~valid, list(RAW_COLUMNS)].copy()
    rejected["reason"] = reasons[~valid]

    candidates = raw.loc[valid, list(RAW_COLUMNS)].copy()
    candidates["observed_at"] = pd.to_datetime(
        candidates["observed_at"], format="%Y-%m-%d"
    )
    candidates["x"] = to_number(candidates["x"])
    y_text = candidates["y"]
    candidates["y"] = to_number(y_text.where(~y_text.isin(MISSING_Y_MARKERS)))

    # Ключ — лише record_id: походження (файл, позиція) у ключ не входить.
    clean = candidates.drop_duplicates(subset="record_id", keep="first")

    quality = {
        "raw_count": len(raw),
        "rejected_count": len(rejected),
        "duplicate_count": len(candidates) - len(clean),
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    balance = (
        quality["rejected_count"] + quality["duplicate_count"] + quality["clean_count"]
    )
    if quality["raw_count"] != balance:
        raise AnalysisError(
            f"raw_count={quality['raw_count']} не дорівнює "
            f"rejected + duplicate + clean = {balance}"
        )
    return CleaningResult(
        clean=clean.reset_index(drop=True),
        rejected=rejected.reset_index(drop=True),
        quality=quality,
    )


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Зведення для кожної групи: кількості, середнє, медіана та y >= T."""
    summary = clean.groupby("group", sort=True).agg(
        rows=("y", "size"),
        known_y=("y", "count"),
        mean_y=("y", "mean"),
        median_y=("y", "median"),
    )
    summary["missing_y"] = summary["rows"] - summary["known_y"]
    # Невідомий y (NaN) дає False в порівнянні, тому в above_count не входить.
    summary["above_count"] = clean["y"].ge(threshold).groupby(clean["group"]).sum()
    return summary.reset_index()[list(GROUP_SUMMARY_COLUMNS)]


def numpy_summary(clean: pd.DataFrame) -> dict[str, float | None]:
    """Середнє та стандартне відхилення (ddof=0) усіх відомих y."""
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    if not np.isfinite(values).all():
        raise AnalysisError("серед відомих y є NaN або нескінченність")
    mean = np.mean(values)
    std = np.std(values, ddof=0)
    if not (np.isfinite(mean) and np.isfinite(std)):
        raise AnalysisError("середнє або стандартне відхилення y не є скінченним")
    return {"mean_y": float(mean), "std_y": float(std)}


def correlation(frame: pd.DataFrame) -> dict[str, Any]:
    """Коефіцієнт Пірсона для повних пар (x, y) з однакових рядків."""
    complete = frame["x"].notna() & frame["y"].notna()
    pairs = frame.loc[complete, ["x", "y"]]
    count = len(pairs)
    if count < MIN_PAIRS:
        return {"pairs": count, "r": None, "status": "insufficient_data"}
    x = pairs["x"].to_numpy(dtype=float)
    y = pairs["y"].to_numpy(dtype=float)
    if np.all(x == x[0]) or np.all(y == y[0]):
        return {"pairs": count, "r": None, "status": "constant_input"}
    r = float(stats.pearsonr(x, y).statistic)
    if not math.isfinite(r):
        raise AnalysisError(f"pearsonr повернув нескінченне значення для {count} пар")
    return {"pairs": count, "r": r, "status": "ok"}


def correlations(clean: pd.DataFrame) -> dict[str, Any]:
    """Кореляція для всього чистого набору та окремо для кожної групи."""
    return {
        "overall": correlation(clean),
        "by_group": {
            str(group): correlation(part)
            for group, part in clean.groupby("group", sort=True)
        },
    }


def analyze(raw: pd.DataFrame, threshold: float, variant: int) -> AnalysisResult:
    """Повний аналіз первинної таблиці без запису файлів."""
    cleaning = clean_table(raw)
    if cleaning.clean.empty:
        raise AnalysisError("після очищення не залишилося жодного придатного рядка")
    summary = {
        "variant": variant,
        "threshold": threshold,
        "quality": cleaning.quality,
        "numpy_summary": numpy_summary(cleaning.clean),
        "correlation": correlations(cleaning.clean),
    }
    return AnalysisResult(
        clean=cleaning.clean,
        rejected=cleaning.rejected,
        group_summary=group_summary(cleaning.clean, threshold),
        summary=summary,
    )
