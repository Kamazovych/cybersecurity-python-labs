"""Побудова синтетичних відповідей NVD для тестів.

Кожен виклик створює новий словник, тому тести не впливають один на одного.
Вектор у тестових оцінках ілюстративний: змінюється лише baseScore чи
поле варіанта, оцінка CVSS не перераховується.
"""

from pathlib import Path
from typing import Any

SAMPLE_PATH = Path(__file__).resolve().parents[1] / "data" / "nvd_sample.json"
SAMPLE_CVE = "CVE-2099-10001"
DESCRIPTION = "Synthetic vulnerability for offline API testing."
VECTOR = "CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H"


def make_metric(
    base_score: Any = 8.8,
    privileges_required: Any = "LOW",
    *,
    metric_type: str = "Primary",
    source: str = "nvd@nist.gov",
) -> dict[str, Any]:
    """Створити один елемент cvssMetricV31."""
    return {
        "source": source,
        "type": metric_type,
        "cvssData": {
            "version": "3.1",
            "vectorString": VECTOR,
            "attackVector": "NETWORK",
            "attackComplexity": "LOW",
            "privilegesRequired": privileges_required,
            "userInteraction": "NONE",
            "scope": "UNCHANGED",
            "confidentialityImpact": "HIGH",
            "integrityImpact": "HIGH",
            "availabilityImpact": "HIGH",
            "baseScore": base_score,
            "baseSeverity": "HIGH",
        },
    }


def make_payload(
    metrics: list[Any] | None = None,
    *,
    cve_id: str = SAMPLE_CVE,
    status: str = "Analyzed",
) -> dict[str, Any]:
    """Створити відповідь NVD з одним записом і списком оцінок v3.1."""
    if metrics is None:
        metrics = [make_metric()]
    return {
        "resultsPerPage": 1,
        "startIndex": 0,
        "totalResults": 1,
        "format": "NVD_CVE",
        "version": "2.0",
        "timestamp": "2026-10-26T00:00:00.000",
        "vulnerabilities": [
            {
                "cve": {
                    "id": cve_id,
                    "vulnStatus": status,
                    "descriptions": [{"lang": "en", "value": DESCRIPTION}],
                    "metrics": {"cvssMetricV31": metrics},
                    "references": [],
                }
            }
        ],
    }


def make_empty_payload() -> dict[str, Any]:
    """Створити відповідь NVD без знайдених записів."""
    return {
        "resultsPerPage": 0,
        "startIndex": 0,
        "totalResults": 0,
        "format": "NVD_CVE",
        "version": "2.0",
        "timestamp": "2026-10-26T00:00:00.000",
        "vulnerabilities": [],
    }


def cve_of(payload: dict[str, Any]) -> dict[str, Any]:
    """Повернути вкладений об'єкт cve єдиного запису відповіді."""
    return payload["vulnerabilities"][0]["cve"]


def cvss_of(payload: dict[str, Any], index: int = 0) -> dict[str, Any]:
    """Повернути cvssData оцінки з указаним індексом."""
    return cve_of(payload)["metrics"]["cvssMetricV31"][index]["cvssData"]
