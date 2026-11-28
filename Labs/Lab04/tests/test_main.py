"""Інтеграційні тести командного інтерфейсу без звернень до мережі."""

import json
from unittest.mock import Mock

import pytest
import requests

from Labs.Lab04 import api_client
from Labs.Lab04 import main as cli
from Labs.Lab04.tests.factories import (
    SAMPLE_CVE,
    SAMPLE_PATH,
    make_empty_payload,
    make_metric,
    make_payload,
)

EXPECTED_SAMPLE_REPORT = {
    "cve_id": "CVE-2099-10001",
    "variant": 10,
    "description": "Synthetic vulnerability for offline API testing.",
    "vuln_status": "Analyzed",
    "cvss_version": "3.1",
    "score": 9.8,
    "score_source": "nvd@nist.gov",
    "vector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
    "rule": {"threshold": 6.0, "field": "privilegesRequired", "expected": "LOW"},
    "observed": "NONE",
    "decision": "other",
}


@pytest.fixture
def forbid_fetch(monkeypatch):
    """Підмінити отримання даних так, щоб будь-який виклик провалював тест."""
    fake_fetch = Mock(side_effect=AssertionError("мережевий запит не очікувався"))
    monkeypatch.setattr(cli.api_client, "fetch_response", fake_fetch)
    return fake_fetch


def write_json(tmp_path, payload):
    path = tmp_path / "response.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def http_error(status):
    response = requests.Response()
    response.status_code = status
    return requests.exceptions.HTTPError(f"{status} Error: details", response=response)


# --- Локальний режим ------------------------------------------------------------


def test_local_run_prints_only_report(capsys, forbid_fetch):
    code = cli.main(["--cve", SAMPLE_CVE, "--input", str(SAMPLE_PATH)])
    captured = capsys.readouterr()

    assert code == 0
    assert json.loads(captured.out) == EXPECTED_SAMPLE_REPORT
    assert captured.err == ""
    forbid_fetch.assert_not_called()


def test_local_run_review_at_threshold(tmp_path, capsys, forbid_fetch):
    path = write_json(tmp_path, make_payload([make_metric(6.0, "LOW")]))

    code = cli.main(["--cve", SAMPLE_CVE, "--input", str(path)])
    report = json.loads(capsys.readouterr().out)

    assert code == 0
    assert report["decision"] == "review"
    assert report["observed"] == "LOW"


def test_local_run_not_found_is_successful(tmp_path, capsys, forbid_fetch):
    path = write_json(tmp_path, make_empty_payload())

    code = cli.main(["--cve", SAMPLE_CVE, "--input", str(path)])

    assert code == 0
    assert json.loads(capsys.readouterr().out)["decision"] == "not_found"


def test_invalid_json_file(tmp_path, capsys, forbid_fetch):
    path = tmp_path / "broken.json"
    path.write_text('{"vulnerabilities": [', encoding="utf-8")

    code = cli.main(["--cve", SAMPLE_CVE, "--input", str(path)])
    captured = capsys.readouterr()

    assert code == 1
    assert captured.out == ""
    assert "некоректний JSON" in captured.err
    assert "Traceback" not in captured.err


def test_missing_file(tmp_path, capsys, forbid_fetch):
    path = tmp_path / "missing.json"

    code = cli.main(["--cve", SAMPLE_CVE, "--input", str(path)])
    captured = capsys.readouterr()

    assert code == 1
    assert captured.out == ""
    assert "файл не знайдено" in captured.err


def test_non_utf8_file(tmp_path, capsys, forbid_fetch):
    path = tmp_path / "cp1251.json"
    path.write_bytes('{"опис": "текст"}'.encode("cp1251"))

    code = cli.main(["--cve", SAMPLE_CVE, "--input", str(path)])

    assert code == 1
    assert "UTF-8" in capsys.readouterr().err


def test_structure_error_in_file(tmp_path, capsys, forbid_fetch):
    payload = make_payload()
    payload["vulnerabilities"] = {"cve": {}}
    path = write_json(tmp_path, payload)

    code = cli.main(["--cve", SAMPLE_CVE, "--input", str(path)])
    captured = capsys.readouterr()

    assert code == 1
    assert captured.out == ""
    assert "некоректна структура даних NVD" in captured.err


def test_invalid_variant_field_in_file(tmp_path, capsys, forbid_fetch):
    path = write_json(tmp_path, make_payload([make_metric(9.8, "MEDIUM")]))

    code = cli.main(["--cve", SAMPLE_CVE, "--input", str(path)])

    assert code == 1
    assert "privilegesRequired" in capsys.readouterr().err


# --- Мережевий режим (без справжньої мережі) --------------------------------------


def test_network_mode_calls_fetch(monkeypatch, capsys):
    fake_fetch = Mock(return_value=make_payload([make_metric(7.0, "LOW")]))
    monkeypatch.setattr(cli.api_client, "fetch_response", fake_fetch)

    code = cli.main(["--cve", SAMPLE_CVE])

    assert code == 0
    fake_fetch.assert_called_once_with(SAMPLE_CVE)
    assert json.loads(capsys.readouterr().out)["decision"] == "review"


def test_network_mode_with_fake_requests_get(monkeypatch, capsys, sample_payload):
    response = Mock(spec=requests.Response)
    response.status_code = 200
    response.json.return_value = sample_payload
    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    code = cli.main(["--cve", SAMPLE_CVE])

    assert code == 0
    assert fake_get.call_args.kwargs["params"] == {"cveId": SAMPLE_CVE}
    assert fake_get.call_args.kwargs["timeout"] == (3.05, 10)
    assert json.loads(capsys.readouterr().out) == EXPECTED_SAMPLE_REPORT


@pytest.mark.parametrize(
    "error, expected_message",
    [
        (requests.exceptions.ConnectTimeout("details"), "таймауту"),
        (requests.exceptions.ReadTimeout("details"), "таймауту"),
        (requests.exceptions.ConnectionError("details"), "з'єднатися"),
        (http_error(404), "статусом 404"),
        (http_error(503), "статусом 503"),
        (api_client.UnexpectedStatusError(302), "статус 302"),
        (requests.exceptions.JSONDecodeError("details", "{", 1), "не є коректним JSON"),
    ],
)
def test_network_errors_are_reported(monkeypatch, capsys, error, expected_message):
    monkeypatch.setattr(cli.api_client, "fetch_response", Mock(side_effect=error))

    code = cli.main(["--cve", SAMPLE_CVE])
    captured = capsys.readouterr()

    assert code == 1
    assert captured.out == ""
    assert expected_message in captured.err
    assert "details" not in captured.err
    assert "Traceback" not in captured.err


def test_http_error_does_not_leak_key(monkeypatch, capsys):
    monkeypatch.setenv("NVD_API_KEY", "fake-secret-key")
    response = Mock(spec=requests.Response)
    response.status_code = 403
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        "403 Client Error: apiKey=fake-secret-key", response=response
    )
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))

    code = cli.main(["--cve", SAMPLE_CVE])
    captured = capsys.readouterr()

    assert code == 1
    assert "403" in captured.err
    assert "fake-secret-key" not in captured.err + captured.out


# --- Аргументи та номер варіанта --------------------------------------------------


@pytest.mark.parametrize(
    "cve",
    [
        "cve-2021-44228",
        "CVE-21-44228",
        "CVE-2021-123",
        "CVE-2021-44228 ",
        "CVE-2021-44228x",
        "CVE-٢٠٢١-44228",  # арабсько-індійські цифри
    ],
)
def test_invalid_cve_argument(capsys, cve):
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["--cve", cve])
    assert exc_info.value.code == 2
    assert "CVE-РРРР-NNNN" in capsys.readouterr().err


def test_missing_cve_argument(capsys):
    with pytest.raises(SystemExit) as exc_info:
        cli.main([])
    assert exc_info.value.code == 2
    assert "--cve" in capsys.readouterr().err


@pytest.mark.parametrize("variant", [0, 16, True, "10", 10.0, None])
def test_invalid_variant_number(monkeypatch, capsys, forbid_fetch, variant):
    monkeypatch.setattr(cli, "VARIANT_NUMBER", variant)

    code = cli.main(["--cve", SAMPLE_CVE, "--input", str(SAMPLE_PATH)])
    captured = capsys.readouterr()

    assert code == 2
    assert captured.out == ""
    assert "VARIANT_NUMBER" in captured.err


def test_variant_is_taken_from_student_module(monkeypatch, capsys):
    monkeypatch.setattr(cli, "VARIANT_NUMBER", 1)

    code = cli.main(["--cve", SAMPLE_CVE, "--input", str(SAMPLE_PATH)])
    report = json.loads(capsys.readouterr().out)

    assert code == 0
    assert report["variant"] == 1
    assert report["decision"] == "review"
