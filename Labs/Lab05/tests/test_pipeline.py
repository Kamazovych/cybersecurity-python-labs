"""Тести ЛР №5: парсинг, очищення, зведення, кореляція та запуск CLI."""

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from Labs.Lab05 import analysis, config, main
from Labs.Lab05.parsing import RAW_COLUMNS, PageStructureError, parse_page

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "variant_10"


# ---------------------------------------------------------------- helpers


def card_html(
    record_id: str | None = "T-001",
    observed_at: str | None = "2026-10-19",
    group: str | None = "group-1",
    x: str | None = "1",
    y: str | None = "10",
) -> str:
    """Картка measurement; None означає, що атрибута чи елемента немає."""
    data_id = "" if record_id is None else f' data-id="{record_id}"'
    parts = [
        f'<article class="measurement"{data_id}>',
        "<h2>Спостереження <span>1</span></h2>",
    ]
    if observed_at is not None:
        parts.append(f'<time datetime="{observed_at}">Дата: {observed_at}</time>')
    for name, value in (("group", group), ("x", x), ("y", y)):
        if value is not None:
            parts.append(f'<span class="{name}"> {value} </span>')
    parts.append("</article>")
    return "\n".join(parts)


def page_html(*cards: str, before: str = "") -> str:
    """Сторінка з контейнером main#measurements і службовим текстом перед ним."""
    return (
        "<!doctype html><html><body><h1>Тест</h1>"
        f'{before}<main id="measurements">{"".join(cards)}</main></body></html>'
    )


def record(**fields: str) -> dict[str, str]:
    """Первинний запис із правильними значеннями за замовчуванням."""
    base = {
        "record_id": "T-001",
        "observed_at": "2026-10-19",
        "group": "group-1",
        "x": "1",
        "y": "10",
    }
    base.update(fields)
    return base


def raw_table(*records: dict[str, str], source_file: str = "page_1.html"):
    """Первинна таблиця з позиціями карток 1, 2, …"""
    rows = [
        {"source_file": source_file, "card_index": index, **item}
        for index, item in enumerate(records, 1)
    ]
    return analysis.make_raw_table(rows)


def control_raw():
    """Контрольний приклад розділу 6.2: x = [1, 2, 3], y = [10, None, 30]."""
    return raw_table(
        record(record_id="C-1", x="1", y="10"),
        record(record_id="C-2", x="2", y=""),
        record(record_id="C-3", x="3", y="30"),
    )


def write_pages(directory: Path, page_1: str, page_2: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "page_1.html").write_text(page_1, encoding="utf-8")
    (directory / "page_2.html").write_text(page_2, encoding="utf-8")
    return directory


# ---------------------------------------------------------------- parsing


def test_card_inside_container_becomes_record():
    html = page_html(card_html("V10-001", "2026-10-19", "group-2", "12,5", "3,00"))

    records = parse_page(html, "page_1.html")

    assert records == [
        {
            "source_file": "page_1.html",
            "card_index": 1,
            "record_id": "V10-001",
            "observed_at": "2026-10-19",
            "group": "group-2",
            "x": "12,5",
            "y": "3,00",
        }
    ]


def test_elements_outside_container_are_skipped():
    outside = '<aside><span class="y">999999</span>Це не запис.</aside>' + card_html(
        "OUT-1"
    )
    html = page_html(card_html("IN-1"), card_html("IN-2"), before=outside)

    records = parse_page(html, "page_1.html")

    assert [item["record_id"] for item in records] == ["IN-1", "IN-2"]
    assert [item["card_index"] for item in records] == [1, 2]
    assert all(item["y"] != "999999" for item in records)


def test_missing_fields_become_empty_strings():
    html = page_html(card_html(record_id=None, observed_at=None, group=None, y=None))

    (item,) = parse_page(html, "page_2.html")

    assert item["record_id"] == ""
    assert item["observed_at"] == ""
    assert item["group"] == ""
    assert item["y"] == ""
    assert item["x"] == "1"


def test_missing_y_marker_is_kept_as_text():
    (item,) = parse_page(page_html(card_html(y="—")), "page_1.html")
    assert item["y"] == "—"


def test_page_without_container_raises():
    html = "<html><body>" + card_html() + "</body></html>"
    with pytest.raises(PageStructureError, match="main#measurements"):
        parse_page(html, "page_1.html")


def test_container_without_cards_raises():
    with pytest.raises(PageStructureError, match="немає карток"):
        parse_page(page_html(), "page_2.html")


def test_variant_pages_have_twenty_cards_each():
    for name in main.PAGE_FILES:
        records = parse_page((DATA_DIR / name).read_text(encoding="utf-8"), name)
        assert len(records) == 20
        assert records[0]["card_index"] == 1
        assert all(set(item) == set(RAW_COLUMNS) for item in records)


# ---------------------------------------------------------------- cleaning


@pytest.mark.parametrize(
    ("text", "expected"),
    [("12,5", 12.5), ("12.5", 12.5), ("0", 0.0), (" 7 ", 7.0), ("1000000", 1e6)],
)
def test_valid_numbers_are_converted(text, expected):
    result = analysis.clean_table(raw_table(record(x=text, y=text)))

    assert result.rejected.empty
    assert result.clean.loc[0, "x"] == pytest.approx(expected)
    assert result.clean.loc[0, "y"] == pytest.approx(expected)


@pytest.mark.parametrize("marker", ["", "—"])
def test_record_with_missing_y_is_kept(marker):
    result = analysis.clean_table(raw_table(record(y=marker)))

    assert result.rejected.empty
    assert result.quality["clean_count"] == 1
    assert result.quality["missing_y_count"] == 1
    assert math.isnan(result.clean.loc[0, "y"])


@pytest.mark.parametrize("bad_y", ["abc", "помилка", "-5", "nan", "inf", "1,2,3"])
def test_record_with_invalid_y_is_rejected(bad_y):
    result = analysis.clean_table(raw_table(record(y=bad_y)))

    assert result.clean.empty
    assert result.quality["rejected_count"] == 1
    assert result.rejected.loc[0, "reason"].startswith("y ")
    assert result.rejected.loc[0, "y"] == bad_y


@pytest.mark.parametrize("bad_x", ["", "-1", "abc", "nan", "inf", "-0,5"])
def test_record_with_invalid_x_is_rejected(bad_x):
    result = analysis.clean_table(raw_table(record(x=bad_x)))

    assert result.clean.empty
    assert "x" in result.rejected.loc[0, "reason"]


@pytest.mark.parametrize(
    "bad_date", ["", "2026-02-30", "2026-13-01", "2026-1-05", "19.10.2026"]
)
def test_record_with_invalid_date_is_rejected(bad_date):
    result = analysis.clean_table(raw_table(record(observed_at=bad_date)))

    assert result.clean.empty
    assert "observed_at" in result.rejected.loc[0, "reason"]


@pytest.mark.parametrize("bad_group", ["", "group-5", "Group-1", "group 1"])
def test_record_with_unknown_group_is_rejected(bad_group):
    result = analysis.clean_table(raw_table(record(group=bad_group)))

    assert result.clean.empty
    assert "груп" in result.rejected.loc[0, "reason"]


def test_empty_record_id_is_rejected_with_first_reason():
    result = analysis.clean_table(raw_table(record(record_id="  ", x="-1")))

    assert result.rejected.loc[0, "reason"] == "порожній record_id"


def test_rejected_table_keeps_headers_when_empty():
    result = analysis.clean_table(raw_table(record()))

    assert result.rejected.empty
    assert list(result.rejected.columns) == list(analysis.REJECTED_COLUMNS)


def test_clean_columns_have_numeric_and_date_types():
    clean = analysis.clean_table(raw_table(record(), record(record_id="T-2"))).clean

    assert list(clean.columns) == list(analysis.CLEAN_COLUMNS)
    assert pd.api.types.is_float_dtype(clean["x"])
    assert pd.api.types.is_float_dtype(clean["y"])
    assert pd.api.types.is_datetime64_any_dtype(clean["observed_at"])


def test_duplicate_id_keeps_first_valid_record():
    raw = pd.concat(
        [
            raw_table(record(record_id="D-1", y="1,00"), source_file="page_1.html"),
            raw_table(
                record(record_id="D-2", y="2"),
                record(record_id="D-1", y="99"),
                source_file="page_2.html",
            ),
        ],
        ignore_index=True,
    )

    result = analysis.clean_table(raw)

    assert result.quality["duplicate_count"] == 1
    assert result.clean["record_id"].tolist() == ["D-1", "D-2"]
    first = result.clean.iloc[0]
    assert (first["source_file"], first["card_index"], first["y"]) == (
        "page_1.html",
        1,
        1.0,
    )


def test_invalid_first_appearance_does_not_count_as_duplicate():
    raw = raw_table(
        record(record_id="D-1", y="abc"),
        record(record_id="D-1", y="5"),
    )

    result = analysis.clean_table(raw)

    assert result.quality["rejected_count"] == 1
    assert result.quality["duplicate_count"] == 0
    assert result.clean.loc[0, "card_index"] == 2


def test_quality_counts_balance_on_variant_data():
    raw = main.load_raw_table(DATA_DIR)
    quality = analysis.clean_table(raw).quality

    assert quality == {
        "raw_count": 40,
        "rejected_count": 4,
        "duplicate_count": 2,
        "clean_count": 34,
        "missing_y_count": 2,
    }
    assert quality["raw_count"] == (
        quality["rejected_count"] + quality["duplicate_count"] + quality["clean_count"]
    )


# ---------------------------------------------------------------- control example


def test_control_example_group_summary():
    clean = analysis.clean_table(control_raw()).clean

    summary = analysis.group_summary(clean, threshold=30)

    assert summary.to_dict("records") == [
        {
            "group": "group-1",
            "rows": 3,
            "known_y": 2,
            "missing_y": 1,
            "mean_y": pytest.approx(20.0),
            "median_y": pytest.approx(20.0),
            "above_count": 1,
        }
    ]


def test_control_example_numpy_summary():
    clean = analysis.clean_table(control_raw()).clean

    result = analysis.numpy_summary(clean)

    assert result["mean_y"] == pytest.approx(20.0)
    assert result["std_y"] == pytest.approx(10.0)


def test_control_example_summary_json_structure():
    result = analysis.analyze(control_raw(), threshold=30, variant=1)

    assert result.summary == {
        "variant": 1,
        "threshold": 30,
        "quality": {
            "raw_count": 3,
            "rejected_count": 0,
            "duplicate_count": 0,
            "clean_count": 3,
            "missing_y_count": 1,
        },
        "numpy_summary": {"mean_y": 20.0, "std_y": 10.0},
        "correlation": {
            "overall": {"pairs": 2, "r": None, "status": "insufficient_data"},
            "by_group": {
                "group-1": {"pairs": 2, "r": None, "status": "insufficient_data"}
            },
        },
    }
    json.dumps(result.summary, allow_nan=False)


def test_group_without_known_y_has_empty_mean_and_zero_above():
    clean = analysis.clean_table(
        raw_table(record(record_id="A", y=""), record(record_id="B", y="—"))
    ).clean

    row = analysis.group_summary(clean, threshold=0).iloc[0]

    assert math.isnan(row["mean_y"])
    assert math.isnan(row["median_y"])
    assert row["above_count"] == 0
    assert analysis.numpy_summary(clean) == {"mean_y": None, "std_y": None}


def test_group_summary_is_sorted_by_group():
    clean = analysis.clean_table(
        raw_table(
            record(record_id="A", group="group-3"),
            record(record_id="B", group="group-1"),
            record(record_id="C", group="group-2"),
        )
    ).clean

    groups = analysis.group_summary(clean, threshold=10)["group"].tolist()

    assert groups == ["group-1", "group-2", "group-3"]


# ---------------------------------------------------------------- correlation


def frame(x, y):
    return pd.DataFrame({"x": x, "y": y}, dtype=float)


def test_opposite_pairs_give_minus_one():
    result = analysis.correlation(frame([1, 2, 3], [3, 2, 1]))

    assert result["status"] == "ok"
    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(-1.0)


def test_pairs_are_taken_from_the_same_rows():
    # Якби пропуск y видаляли окремо від x, пари зсунулися б і r ≠ 1.
    result = analysis.correlation(frame([1, 2, 3, 4], [2, None, 6, 8]))

    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(1.0)


@pytest.mark.parametrize(("x", "y"), [([5, 5, 5], [1, 2, 3]), ([1, 2, 3], [7, 7, 7])])
def test_constant_column_gives_constant_input(x, y):
    assert analysis.correlation(frame(x, y)) == {
        "pairs": 3,
        "r": None,
        "status": "constant_input",
    }


def test_fewer_than_three_pairs_checked_before_constant():
    assert analysis.correlation(frame([5, 5], [5, 5])) == {
        "pairs": 2,
        "r": None,
        "status": "insufficient_data",
    }


def test_variant_correlation_statuses():
    result = analysis.analyze(main.load_raw_table(DATA_DIR), threshold=20, variant=10)
    correlation = result.summary["correlation"]

    assert correlation["overall"]["pairs"] == 32
    assert correlation["overall"]["status"] == "ok"
    assert correlation["by_group"]["group-4"] == {
        "pairs": 8,
        "r": None,
        "status": "constant_input",
    }
    summary = result.group_summary.set_index("group")
    assert summary["rows"].tolist() == [9, 9, 8, 8]
    assert summary["known_y"].tolist() == [8, 8, 8, 8]


def test_no_valid_rows_raises_analysis_error():
    with pytest.raises(analysis.AnalysisError, match="придатного"):
        analysis.analyze(raw_table(record(x="abc")), threshold=20, variant=10)


# ---------------------------------------------------------------- CLI


def run_cli(input_dir: Path, output_dir: Path) -> int:
    return main.main(["--input-dir", str(input_dir), "--output-dir", str(output_dir)])


def test_settings_of_own_variant():
    settings = config.get_settings(10)
    assert (settings.variant, settings.threshold) == (10, 20)
    with pytest.raises(ValueError, match="варіанта"):
        config.get_settings(1)


def test_main_writes_four_output_files(tmp_path, capsys):
    output_dir = tmp_path / "results" / "run_01"

    assert run_cli(DATA_DIR, output_dir) == main.EXIT_OK

    assert sorted(p.name for p in output_dir.iterdir()) == sorted(main.OUTPUT_FILES)
    summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    assert (summary["variant"], summary["threshold"]) == (10, 20)
    assert summary["quality"]["clean_count"] == 34
    clean_lines = (output_dir / "clean.csv").read_text(encoding="utf-8").splitlines()
    assert clean_lines[0] == ",".join(analysis.CLEAN_COLUMNS)
    assert clean_lines[-1] == "page_2.html,14,V10-034,2026-10-21,group-2,350.0,"
    assert "Результати записано" in capsys.readouterr().out


def test_main_refuses_non_empty_output_dir(tmp_path, capsys):
    output_dir = tmp_path / "run"
    output_dir.mkdir()
    (output_dir / "old.txt").write_text("старий результат", encoding="utf-8")

    assert run_cli(DATA_DIR, output_dir) == main.EXIT_FAILURE

    assert [p.name for p in output_dir.iterdir()] == ["old.txt"]
    assert "не порожній" in capsys.readouterr().err


def test_main_reports_missing_file(tmp_path, capsys):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "page_1.html").write_text(page_html(card_html()), encoding="utf-8")

    assert run_cli(input_dir, tmp_path / "out") == main.EXIT_FAILURE

    err = capsys.readouterr().err
    assert "файл не знайдено" in err
    assert "page_2.html" in err
    assert "Traceback" not in err
    assert not (tmp_path / "out").exists()


def test_main_reports_invalid_utf8(tmp_path, capsys):
    input_dir = write_pages(tmp_path / "input", page_html(card_html()), "")
    (input_dir / "page_2.html").write_bytes(b"\xff\xfe\x00broken")

    assert run_cli(input_dir, tmp_path / "out") == main.EXIT_FAILURE
    assert "UTF-8" in capsys.readouterr().err


def test_main_reports_page_structure_error(tmp_path, capsys):
    input_dir = write_pages(
        tmp_path / "input", page_html(card_html()), "<html><body></body></html>"
    )

    assert run_cli(input_dir, tmp_path / "out") == main.EXIT_FAILURE
    assert "page_2.html" in capsys.readouterr().err


def test_main_fails_without_valid_rows(tmp_path, capsys):
    bad = page_html(card_html(x="abc"))
    input_dir = write_pages(tmp_path / "input", bad, bad)

    assert run_cli(input_dir, tmp_path / "out") == main.EXIT_FAILURE

    assert "придатного" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_main_with_all_y_missing_writes_null_statistics(tmp_path):
    cards = [card_html(f"M-{i}", x=str(i), y="—") for i in range(1, 5)]
    input_dir = write_pages(
        tmp_path / "input", page_html(*cards[:2]), page_html(*cards[2:])
    )
    output_dir = tmp_path / "out"

    assert run_cli(input_dir, output_dir) == main.EXIT_OK

    summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["numpy_summary"] == {"mean_y": None, "std_y": None}
    assert summary["correlation"]["overall"]["status"] == "insufficient_data"
    rows = (output_dir / "group_summary.csv").read_text(encoding="utf-8").splitlines()
    assert rows[1] == "group-1,4,0,4,,,0"


def test_main_reports_incomplete_result_on_write_error(tmp_path, monkeypatch, capsys):
    def fail(*_args):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(main, "write_outputs", fail)

    assert run_cli(DATA_DIR, tmp_path / "out") == main.EXIT_FAILURE

    captured = capsys.readouterr()
    assert "результат неповний" in captured.err
    assert "Результати записано" not in captured.out


def test_main_rejects_unknown_variant(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(main, "VARIANT_NUMBER", 3)

    assert run_cli(DATA_DIR, tmp_path / "out") == main.EXIT_FAILURE
    assert "варіанта 3" in capsys.readouterr().err
