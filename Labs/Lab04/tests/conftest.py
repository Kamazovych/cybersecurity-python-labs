"""Спільні фікстури тестів ЛР №4."""

import json
from typing import Any

import pytest

from Labs.Lab04.tests.factories import SAMPLE_PATH


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    """Заборонити справжні запити Requests і прибрати успадкований ключ."""
    monkeypatch.delenv("NVD_API_KEY", raising=False)
    monkeypatch.delattr("requests.sessions.Session.request")


@pytest.fixture
def sample_payload() -> dict[str, Any]:
    """Новий словник із синтетичною відповіддю NVD для кожного тесту."""
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
