"""Тести HTTP-клієнта: підміняється лише requests.get, клієнт — справжній."""

from unittest.mock import Mock

import pytest
import requests

from Labs.Lab04 import api_client
from Labs.Lab04.tests.factories import SAMPLE_CVE

NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
FAKE_KEY = "fake-key-0000"


def make_response(status_code: int = 200, payload=None) -> Mock:
    """Створити двійник requests.Response із заданим статусом і JSON."""
    response = Mock(spec=requests.Response)
    response.status_code = status_code
    response.headers = {"Content-Type": "application/json; charset=utf-8"}
    response.json.return_value = payload
    return response


# --- Заголовки ----------------------------------------------------------------


def test_headers_without_key():
    assert api_client.build_headers() == {"Accept": "application/json"}


@pytest.mark.parametrize("value", ["", "   ", "\t\n"])
def test_headers_ignore_empty_key(monkeypatch, value):
    monkeypatch.setenv("NVD_API_KEY", value)
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_headers_with_fake_key_are_read_at_call_time(monkeypatch):
    assert "apiKey" not in api_client.build_headers()
    monkeypatch.setenv("NVD_API_KEY", f"  {FAKE_KEY}  ")
    assert api_client.build_headers() == {
        "Accept": "application/json",
        "apiKey": FAKE_KEY,
    }


# --- Успішний запит -------------------------------------------------------------


def test_fetch_uses_expected_request(monkeypatch):
    payload = {"startIndex": 0, "totalResults": 0, "vulnerabilities": []}
    response = make_response(payload=payload)
    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    assert api_client.fetch_response(SAMPLE_CVE) == payload
    fake_get.assert_called_once_with(
        NVD_URL,
        params={"cveId": SAMPLE_CVE},
        headers={"Accept": "application/json"},
        timeout=(3.05, 10),
        allow_redirects=False,
    )
    response.raise_for_status.assert_called_once_with()


def test_fetch_sends_key_only_in_header(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", FAKE_KEY)
    fake_get = Mock(return_value=make_response(payload={"vulnerabilities": []}))
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    api_client.fetch_response(SAMPLE_CVE)

    assert fake_get.call_args.args == (NVD_URL,)
    assert fake_get.call_args.kwargs["params"] == {"cveId": SAMPLE_CVE}
    assert fake_get.call_args.kwargs["headers"] == {
        "Accept": "application/json",
        "apiKey": FAKE_KEY,
    }


# --- Помилки ------------------------------------------------------------------


@pytest.mark.parametrize(
    "error",
    [
        requests.exceptions.ConnectionError("connection refused"),
        requests.exceptions.ConnectTimeout("connect timeout"),
        requests.exceptions.ReadTimeout("read timeout"),
    ],
)
def test_fetch_propagates_network_errors_without_retry(monkeypatch, error):
    fake_get = Mock(side_effect=error)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    with pytest.raises(type(error)):
        api_client.fetch_response(SAMPLE_CVE)
    fake_get.assert_called_once()


def test_fetch_raises_http_error(monkeypatch):
    response = make_response(status_code=503)
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        "503 Server Error", response=response
    )
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))

    with pytest.raises(requests.exceptions.HTTPError) as exc_info:
        api_client.fetch_response(SAMPLE_CVE)
    assert exc_info.value.response.status_code == 503
    response.json.assert_not_called()


@pytest.mark.parametrize("status", [204, 301, 302])
def test_fetch_rejects_unexpected_status(monkeypatch, status):
    response = make_response(status_code=status)
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))

    with pytest.raises(api_client.UnexpectedStatusError) as exc_info:
        api_client.fetch_response(SAMPLE_CVE)
    assert exc_info.value.status_code == status
    response.json.assert_not_called()


def test_fetch_raises_on_invalid_json(monkeypatch):
    response = make_response()
    response.json.side_effect = requests.exceptions.JSONDecodeError(
        "Invalid JSON", "{", 1
    )
    monkeypatch.setattr(api_client.requests, "get", Mock(return_value=response))

    with pytest.raises(requests.exceptions.JSONDecodeError):
        api_client.fetch_response(SAMPLE_CVE)


def test_real_requests_are_blocked_by_conftest():
    with pytest.raises(AttributeError):
        requests.get(NVD_URL, timeout=(3.05, 10))
