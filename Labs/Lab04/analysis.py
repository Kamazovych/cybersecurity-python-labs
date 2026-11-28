"""Перевірка відповіді NVD та застосування правила варіанта.

Функції модуля працюють лише з переданими аргументами: не читають файлів
і змінних середовища, не виконують HTTP-запитів і нічого не друкують.
За порушення контракту даних піднімається NvdDataError (підклас ValueError).
"""

import copy
import math
from dataclasses import dataclass
from typing import Any

REJECTED_STATUS = "Rejected"
PRIMARY_TYPE = "Primary"
SUPPORTED_CVSS_VERSION = "3.1"
MIN_SCORE = 0.0
MAX_SCORE = 10.0

NOT_FOUND = "not_found"
REJECTED = "rejected"
INSUFFICIENT_DATA = "insufficient_data"
REVIEW = "review"
OTHER = "other"

# Допустимі значення полів cvssData (таблиця розділу 2.2 методички).
ALLOWED_VALUES: dict[str, tuple[str, ...]] = {
    "attackVector": ("NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"),
    "attackComplexity": ("LOW", "HIGH"),
    "privilegesRequired": ("NONE", "LOW", "HIGH"),
    "userInteraction": ("NONE", "REQUIRED"),
    "scope": ("UNCHANGED", "CHANGED"),
    "confidentialityImpact": ("NONE", "LOW", "HIGH"),
    "integrityImpact": ("NONE", "LOW", "HIGH"),
    "availabilityImpact": ("NONE", "LOW", "HIGH"),
}


class NvdDataError(ValueError):
    """Відповідь NVD порушує очікуваний контракт даних."""


@dataclass(frozen=True)
class Rule:
    """Правило відбору: score >= threshold і cvssData[field] == expected."""

    threshold: float
    field: str
    expected: str

    def as_dict(self) -> dict[str, Any]:
        """Подати правило як об'єкт для JSON-звіту."""
        return {
            "threshold": self.threshold,
            "field": self.field,
            "expected": self.expected,
        }


RULES: dict[int, Rule] = {
    1: Rule(7.0, "attackVector", "NETWORK"),
    2: Rule(8.0, "attackComplexity", "LOW"),
    3: Rule(7.0, "privilegesRequired", "NONE"),
    4: Rule(8.0, "userInteraction", "NONE"),
    5: Rule(7.0, "confidentialityImpact", "HIGH"),
    6: Rule(7.0, "integrityImpact", "HIGH"),
    7: Rule(7.0, "availabilityImpact", "HIGH"),
    8: Rule(9.0, "scope", "CHANGED"),
    9: Rule(5.0, "attackVector", "LOCAL"),
    10: Rule(6.0, "privilegesRequired", "LOW"),
    11: Rule(6.0, "userInteraction", "REQUIRED"),
    12: Rule(6.0, "confidentialityImpact", "LOW"),
    13: Rule(6.0, "integrityImpact", "LOW"),
    14: Rule(6.0, "availabilityImpact", "LOW"),
    15: Rule(8.0, "attackComplexity", "HIGH"),
}


def get_rule(variant: int) -> Rule:
    """Повернути правило для номера варіанта (ціле число 1–15, не bool)."""
    # type(...) is int відкидає bool, float і рядки на кшталт "10".
    rule = RULES.get(variant) if type(variant) is int else None
    if rule is None:
        raise ValueError(
            f"номер варіанта має бути цілим числом від 1 до {len(RULES)}, "
            f"отримано {variant!r}"
        )
    return rule


def _optional_string(container: dict[str, Any], key: str, name: str) -> str | None:
    """Відсутнє поле -> None; наявне має бути непорожнім рядком."""
    if key not in container:
        return None
    value = container[key]
    if not isinstance(value, str) or not value.strip():
        raise NvdDataError(f"{name} має бути непорожнім рядком")
    return value


def _is_valid_score(value: object) -> bool:
    """Перевірити, що оцінка — скінченне число від 0 до 10 і не bool."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    if isinstance(value, float) and not math.isfinite(value):
        return False
    return MIN_SCORE <= value <= MAX_SCORE


def _select_description(cve: dict[str, Any]) -> str | None:
    """Повернути перший непорожній англійський опис або None."""
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    if not isinstance(descriptions, list):
        raise NvdDataError("cve.descriptions має бути списком")
    selected = None
    for index, item in enumerate(descriptions):
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("lang"), str)
            or not isinstance(item.get("value"), str)
        ):
            raise NvdDataError(
                f"cve.descriptions[{index}] має бути об'єктом із рядками lang і value"
            )
        if selected is None and item["lang"] == "en" and item["value"].strip():
            selected = item["value"]
    return selected


def _parse_metric(entry: dict[str, Any]) -> dict[str, Any]:
    """Перевірити вибрану оцінку CVSS v3.1 і повернути потрібні поля."""
    cvss_data = entry.get("cvssData")
    if not isinstance(cvss_data, dict):
        raise NvdDataError("cvssData вибраної оцінки має бути об'єктом")
    if "baseScore" not in cvss_data:
        raise NvdDataError("у вибраній оцінці відсутнє cvssData.baseScore")
    score = cvss_data["baseScore"]
    if not _is_valid_score(score):
        raise NvdDataError(
            "cvssData.baseScore має бути скінченним числом від 0 до 10 (не bool)"
        )
    version = _optional_string(cvss_data, "version", "cvssData.version")
    if version is not None and version != SUPPORTED_CVSS_VERSION:
        raise NvdDataError(
            f"cvssData.version має дорівнювати {SUPPORTED_CVSS_VERSION!r}, "
            f"отримано {version!r}"
        )
    return {
        "score": score,
        "source": _optional_string(entry, "source", "source вибраної оцінки"),
        "version": version,
        "vector": _optional_string(cvss_data, "vectorString", "cvssData.vectorString"),
        "cvss_data": copy.deepcopy(cvss_data),
    }


def _select_metric(cve: dict[str, Any]) -> dict[str, Any] | None:
    """Вибрати першу оцінку Primary, інакше першу оцінку зі списку v3.1."""
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    if not isinstance(metrics, dict):
        raise NvdDataError("cve.metrics має бути об'єктом")
    if "cvssMetricV31" not in metrics:
        return None
    entries = metrics["cvssMetricV31"]
    if not isinstance(entries, list):
        raise NvdDataError("metrics.cvssMetricV31 має бути списком")
    if not entries:
        return None
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise NvdDataError(f"metrics.cvssMetricV31[{index}] має бути об'єктом")
    selected = next(
        (entry for entry in entries if entry.get("type") == PRIMARY_TYPE),
        entries[0],
    )
    return _parse_metric(selected)


def extract_record(payload: Any, cve_id: str) -> dict[str, Any] | None:
    """Перевірити відповідь NVD і повернути внутрішній запис або None.

    None означає, що пошук повернув порожній список vulnerabilities.
    Внутрішній запис має формат::

        {
            "vuln_status": str | None,   # cve.vulnStatus
            "description": str | None,   # перший непорожній опис "en"
            "metric": None | {           # вибрана оцінка CVSS v3.1
                "score": int | float,    # cvssData.baseScore
                "source": str | None,    # source вибраної оцінки
                "version": str | None,   # cvssData.version ("3.1")
                "vector": str | None,    # cvssData.vectorString
                "cvss_data": dict,       # глибока копія cvssData
            },
        }

    Для статусу Rejected або відсутнього статусу оцінки не аналізуються,
    і metric дорівнює None. Також metric дорівнює None, якщо оцінки v3.1 немає.
    Переданий payload не змінюється.
    """
    if not isinstance(payload, dict):
        raise NvdDataError("відповідь NVD має бути об'єктом JSON")
    if "vulnerabilities" not in payload:
        raise NvdDataError("у відповіді відсутнє поле vulnerabilities")
    vulnerabilities = payload["vulnerabilities"]
    if not isinstance(vulnerabilities, list):
        raise NvdDataError("vulnerabilities має бути списком")
    if not vulnerabilities:
        return None
    if len(vulnerabilities) > 1:
        raise NvdDataError(
            "для точного ідентифікатора очікується не більше одного запису, "
            f"отримано {len(vulnerabilities)}"
        )
    item = vulnerabilities[0]
    if not isinstance(item, dict) or not isinstance(item.get("cve"), dict):
        raise NvdDataError("елемент vulnerabilities має містити об'єкт cve")
    cve = item["cve"]
    record_id = cve.get("id")
    if not isinstance(record_id, str):
        raise NvdDataError("cve.id має бути рядком")
    if record_id != cve_id:
        raise NvdDataError(
            f"cve.id {record_id!r} не збігається із запитаним {cve_id!r}"
        )

    status = _optional_string(cve, "vulnStatus", "cve.vulnStatus")
    description = _select_description(cve)
    metric = None
    if status is not None and status != REJECTED_STATUS:
        metric = _select_metric(cve)
    return {"vuln_status": status, "description": description, "metric": metric}


def build_report(
    record: dict[str, Any] | None, cve_id: str, variant: int
) -> dict[str, Any]:
    """Застосувати правило варіанта до внутрішнього запису і сформувати звіт.

    Стани перевіряються в порядку: not_found, rejected, insufficient_data,
    review, other. Значення поля варіанта береться з тієї самої вибраної
    оцінки, що й baseScore.
    """
    rule = get_rule(variant)
    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": rule.as_dict(),
        "observed": None,
        "decision": NOT_FOUND,
    }
    if record is None:
        return report

    status = record["vuln_status"]
    report["vuln_status"] = status
    report["description"] = record["description"]
    if status == REJECTED_STATUS:
        report["decision"] = REJECTED
        return report

    metric = record["metric"]
    if status is None or metric is None:
        report["decision"] = INSUFFICIENT_DATA
        return report

    report["cvss_version"] = metric["version"]
    report["score"] = metric["score"]
    report["score_source"] = metric["source"]
    report["vector"] = metric["vector"]

    cvss_data = metric["cvss_data"]
    if rule.field not in cvss_data:
        report["decision"] = INSUFFICIENT_DATA
        return report
    observed = cvss_data[rule.field]
    if not isinstance(observed, str):
        received = "null" if observed is None else type(observed).__name__
        raise NvdDataError(
            f"cvssData.{rule.field} має бути рядком, отримано {received}"
        )
    if observed not in ALLOWED_VALUES[rule.field]:
        raise NvdDataError(
            f"cvssData.{rule.field} має недопустиме значення {observed!r}"
        )

    report["observed"] = observed
    if metric["score"] >= rule.threshold and observed == rule.expected:
        report["decision"] = REVIEW
    else:
        report["decision"] = OTHER
    return report
