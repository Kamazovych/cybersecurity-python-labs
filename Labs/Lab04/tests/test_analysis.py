"""Модульні тести перевірки даних і правила варіанта 10.

Правило варіанта 10: score >= 6.0 і privilegesRequired == "LOW".
"""

import copy
import math

import pytest

from Labs.Lab04 import analysis
from Labs.Lab04.tests.factories import (
    DESCRIPTION,
    SAMPLE_CVE,
    VECTOR,
    cve_of,
    cvss_of,
    make_empty_payload,
    make_metric,
    make_payload,
)

VARIANT = 10
RULE_V10 = {"threshold": 6.0, "field": "privilegesRequired", "expected": "LOW"}


def analyze(payload, variant=VARIANT):
    """Пройти обидва етапи аналізу для запитаного SAMPLE_CVE."""
    record = analysis.extract_record(payload, SAMPLE_CVE)
    return analysis.build_report(record, SAMPLE_CVE, variant)


# --- Синтетичний файл ------------------------------------------------------


def test_sample_payload_report_for_variant_10(sample_payload):
    assert analyze(sample_payload) == {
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


@pytest.mark.parametrize(
    "variant, expected",
    [
        (1, "review"),
        (2, "review"),
        (3, "review"),
        (4, "review"),
        (5, "review"),
        (6, "review"),
        (7, "review"),
        (8, "other"),
        (9, "other"),
        (10, "other"),
        (11, "other"),
        (12, "other"),
        (13, "other"),
        (14, "other"),
        (15, "other"),
    ],
)
def test_sample_payload_decision_for_every_variant(sample_payload, variant, expected):
    assert analyze(sample_payload, variant)["decision"] == expected


# --- Межа порога та ознака варіанта -------------------------------------------


@pytest.mark.parametrize(
    "score, privileges, expected",
    [
        pytest.param(5.9, "LOW", "other", id="below-threshold"),
        pytest.param(6.0, "LOW", "review", id="at-threshold"),
        pytest.param(6.1, "LOW", "review", id="above-threshold"),
        pytest.param(6, "LOW", "review", id="integer-at-threshold"),
        pytest.param(0.0, "LOW", "other", id="min-score"),
        pytest.param(10.0, "LOW", "review", id="max-score"),
        pytest.param(9.8, "NONE", "other", id="high-score-none-privileges"),
        pytest.param(9.8, "HIGH", "other", id="high-score-high-privileges"),
    ],
)
def test_threshold_and_field(score, privileges, expected):
    report = analyze(make_payload([make_metric(score, privileges)]))
    assert report["decision"] == expected
    assert report["score"] == score
    assert report["observed"] == privileges


def test_review_report_at_threshold():
    report = analyze(make_payload([make_metric(6.0, "LOW")]))
    assert report == {
        "cve_id": SAMPLE_CVE,
        "variant": 10,
        "description": DESCRIPTION,
        "vuln_status": "Analyzed",
        "cvss_version": "3.1",
        "score": 6.0,
        "score_source": "nvd@nist.gov",
        "vector": VECTOR,
        "rule": RULE_V10,
        "observed": "LOW",
        "decision": "review",
    }


# --- Стани not_found, rejected, insufficient_data ----------------------------


def test_not_found_report():
    record = analysis.extract_record(make_empty_payload(), SAMPLE_CVE)
    assert record is None
    assert analysis.build_report(record, SAMPLE_CVE, VARIANT) == {
        "cve_id": SAMPLE_CVE,
        "variant": 10,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": RULE_V10,
        "observed": None,
        "decision": "not_found",
    }


def test_rejected_ignores_high_score():
    payload = make_payload([make_metric(9.8, "LOW")], status="Rejected")
    assert analyze(payload) == {
        "cve_id": SAMPLE_CVE,
        "variant": 10,
        "description": DESCRIPTION,
        "vuln_status": "Rejected",
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": RULE_V10,
        "observed": None,
        "decision": "rejected",
    }


def test_rejected_does_not_analyze_metrics():
    payload = make_payload(status="Rejected")
    cve_of(payload)["metrics"] = None
    assert analyze(payload)["decision"] == "rejected"


def test_missing_status_gives_insufficient_data():
    payload = make_payload([make_metric(9.8, "LOW")])
    del cve_of(payload)["vulnStatus"]
    report = analyze(payload)
    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] is None
    assert report["description"] == DESCRIPTION
    assert report["score"] is None
    assert report["observed"] is None


def _remove_metrics(cve):
    del cve["metrics"]


def _only_cvss_v2(cve):
    cve["metrics"] = {
        "cvssMetricV2": [
            {
                "source": "nvd@nist.gov",
                "type": "Primary",
                "cvssData": {"version": "2.0", "baseScore": 10.0},
            }
        ]
    }


def _empty_v31_list(cve):
    cve["metrics"]["cvssMetricV31"] = []


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(_remove_metrics, id="no-metrics"),
        pytest.param(_only_cvss_v2, id="only-cvss-v2"),
        pytest.param(_empty_v31_list, id="empty-v31-list"),
    ],
)
def test_missing_v31_score_gives_insufficient_data(mutate):
    payload = make_payload()
    mutate(cve_of(payload))
    report = analyze(payload)
    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] == "Analyzed"
    assert report["score"] is None
    assert report["observed"] is None


def test_missing_variant_field_gives_insufficient_data():
    payload = make_payload([make_metric(9.8, "LOW")])
    del cvss_of(payload)["privilegesRequired"]
    report = analyze(payload)
    assert report["decision"] == "insufficient_data"
    assert report["score"] == 9.8
    assert report["observed"] is None


# --- Некоректні значення ------------------------------------------------------


@pytest.mark.parametrize("value", [None, "low", "MEDIUM", "", 1, True, ["LOW"]])
def test_invalid_variant_field_raises_in_build_report(value):
    payload = make_payload([make_metric(9.8, value)])
    record = analysis.extract_record(payload, SAMPLE_CVE)
    with pytest.raises(ValueError):
        analysis.build_report(record, SAMPLE_CVE, VARIANT)


@pytest.mark.parametrize(
    "score",
    ["9.8", True, False, None, math.nan, math.inf, -math.inf, -0.1, 10.1, [9.8]],
)
def test_invalid_base_score_raises(score):
    payload = make_payload([make_metric(score, "LOW")])
    with pytest.raises(ValueError):
        analysis.extract_record(payload, SAMPLE_CVE)


def test_missing_base_score_raises():
    payload = make_payload()
    del cvss_of(payload)["baseScore"]
    with pytest.raises(ValueError):
        analysis.extract_record(payload, SAMPLE_CVE)


# --- Вибір оцінки -------------------------------------------------------------


def test_first_primary_has_priority_over_earlier_secondary():
    payload = make_payload(
        [
            make_metric(
                9.0, "LOW", metric_type="Secondary", source="vendor@example.invalid"
            ),
            make_metric(5.0, "LOW", metric_type="Primary", source="nvd@nist.gov"),
            make_metric(
                7.0, "LOW", metric_type="Primary", source="late@example.invalid"
            ),
        ]
    )
    report = analyze(payload)
    assert report["score"] == 5.0
    assert report["score_source"] == "nvd@nist.gov"
    assert report["decision"] == "other"


def test_first_metric_is_used_without_primary():
    payload = make_payload(
        [
            make_metric(
                7.5, "LOW", metric_type="Secondary", source="first@example.invalid"
            ),
            make_metric(
                3.0, "NONE", metric_type="Secondary", source="second@example.invalid"
            ),
        ]
    )
    report = analyze(payload)
    assert report["score"] == 7.5
    assert report["score_source"] == "first@example.invalid"
    assert report["observed"] == "LOW"
    assert report["decision"] == "review"


def test_other_metrics_are_not_analyzed():
    payload = make_payload(
        [
            make_metric(7.0, "LOW"),
            make_metric("bad", None, metric_type="Secondary"),
        ]
    )
    assert analyze(payload)["decision"] == "review"


def test_optional_metric_fields_may_be_absent():
    payload = make_payload([make_metric(7.0, "LOW")])
    del cvss_of(payload)["version"]
    del cvss_of(payload)["vectorString"]
    del cve_of(payload)["metrics"]["cvssMetricV31"][0]["source"]
    report = analyze(payload)
    assert report["cvss_version"] is None
    assert report["vector"] is None
    assert report["score_source"] is None
    assert report["decision"] == "review"


# --- Структура відповіді ------------------------------------------------------


def _vulnerabilities_not_list(payload):
    payload["vulnerabilities"] = {"cve": cve_of(payload)}


def _two_records(payload):
    payload["vulnerabilities"].append(copy.deepcopy(payload["vulnerabilities"][0]))


def _item_not_dict(payload):
    payload["vulnerabilities"] = ["CVE-2099-10001"]


def _cve_missing(payload):
    del payload["vulnerabilities"][0]["cve"]


def _other_cve_id(payload):
    cve_of(payload)["id"] = "CVE-2099-10002"


def _cve_id_not_string(payload):
    cve_of(payload)["id"] = 209910001


def _empty_status(payload):
    cve_of(payload)["vulnStatus"] = ""


def _status_not_string(payload):
    cve_of(payload)["vulnStatus"] = 1


def _descriptions_not_list(payload):
    cve_of(payload)["descriptions"] = "Synthetic"


def _description_without_lang(payload):
    cve_of(payload)["descriptions"] = [{"value": "Synthetic"}]


def _metrics_null(payload):
    cve_of(payload)["metrics"] = None


def _v31_null(payload):
    cve_of(payload)["metrics"]["cvssMetricV31"] = None


def _metric_not_dict(payload):
    cve_of(payload)["metrics"]["cvssMetricV31"].append("Primary")


def _cvss_data_missing(payload):
    del cve_of(payload)["metrics"]["cvssMetricV31"][0]["cvssData"]


def _wrong_cvss_version(payload):
    cvss_of(payload)["version"] = "3.0"


def _empty_vector(payload):
    cvss_of(payload)["vectorString"] = ""


def _source_not_string(payload):
    cve_of(payload)["metrics"]["cvssMetricV31"][0]["source"] = 42


@pytest.mark.parametrize(
    "mutate",
    [
        _vulnerabilities_not_list,
        _two_records,
        _item_not_dict,
        _cve_missing,
        _other_cve_id,
        _cve_id_not_string,
        _empty_status,
        _status_not_string,
        _descriptions_not_list,
        _description_without_lang,
        _metrics_null,
        _v31_null,
        _metric_not_dict,
        _cvss_data_missing,
        _wrong_cvss_version,
        _empty_vector,
        _source_not_string,
    ],
)
def test_invalid_structure_raises(mutate):
    payload = make_payload()
    mutate(payload)
    with pytest.raises(ValueError):
        analysis.extract_record(payload, SAMPLE_CVE)


@pytest.mark.parametrize("payload", [None, [], "{}", {"totalResults": 0}])
def test_payload_without_vulnerabilities_list_raises(payload):
    with pytest.raises(ValueError):
        analysis.extract_record(payload, SAMPLE_CVE)


# --- Опис і незмінність вхідних даних -------------------------------------------


def test_first_non_empty_english_description_is_selected():
    payload = make_payload()
    cve_of(payload)["descriptions"] = [
        {"lang": "es", "value": "Vulnerabilidad sintética."},
        {"lang": "en", "value": "   "},
        {"lang": "en", "value": "First English description."},
        {"lang": "en", "value": "Second English description."},
    ]
    assert analyze(payload)["description"] == "First English description."


def test_description_is_none_without_english_text():
    payload = make_payload()
    cve_of(payload)["descriptions"] = [{"lang": "es", "value": "Vulnerabilidad."}]
    assert analyze(payload)["description"] is None


def test_analysis_does_not_modify_payload(sample_payload):
    original = copy.deepcopy(sample_payload)
    record = analysis.extract_record(sample_payload, SAMPLE_CVE)
    analysis.build_report(record, SAMPLE_CVE, VARIANT)
    assert sample_payload == original

    record["metric"]["cvss_data"]["privilegesRequired"] = "LOW"
    assert cvss_of(sample_payload)["privilegesRequired"] == "NONE"


@pytest.mark.parametrize("variant", [0, 16, -1, True, "10", 10.0, None])
def test_build_report_rejects_invalid_variant(variant):
    with pytest.raises(ValueError):
        analysis.build_report(None, SAMPLE_CVE, variant)
