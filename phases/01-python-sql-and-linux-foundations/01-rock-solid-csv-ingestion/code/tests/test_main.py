"""Behavioural tests: every trap in the sample file, plus the contract file."""

import importlib.util
import sys
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_01_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"
SAMPLE = DATA / "sample" / "messy_orders.csv"


def test_detect_encoding_falls_back_to_latin1():
    text, codec = main.detect_encoding("café".encode("latin-1"))
    assert codec == "latin-1"
    assert "caf" in text


def test_detect_encoding_prefers_utf8():
    _, codec = main.detect_encoding("café".encode())
    assert codec == "utf-8"


def test_sniff_delimiter_semicolon():
    assert main.sniff_delimiter("a;b;c\n1;2;3\n") == ";"


def test_sniff_delimiter_fallback_on_single_column():
    # One column, no delimiter anywhere: Sniffer raises, fallback returns comma.
    assert main.sniff_delimiter("just_one_column\nvalue\n") == ","


def test_coerce_row_happy_path():
    row, reject = main.coerce_row(
        ["7", "Ada", "2", "19.99", "2026-01-15"], main.ORDERS_SCHEMA, line_no=2
    )
    assert reject is None
    assert row == {
        "order_id": 7,
        "customer": "Ada",
        "quantity": 2,
        "unit_price": 19.99,
        "order_date": main.date(2026, 1, 15),
    }


def test_coerce_row_bad_float_becomes_reject_with_reason():
    row, reject = main.coerce_row(
        ["7", "Ada", "2", "N/A", "2026-01-15"], main.ORDERS_SCHEMA, line_no=6
    )
    assert row is None
    assert reject.line_no == 6
    assert "unit_price" in reject.reason


def test_ingest_sample_counts_and_reasons():
    result = main.ingest(SAMPLE)
    assert result.delimiter == ";"
    assert len(result.rows) == 6
    assert len(result.rejects) == 3
    reasons = " | ".join(r.reason for r in result.rejects)
    assert "expected 5 fields" in reasons
    assert "unit_price" in reasons
    assert "order_date" in reasons


def test_clean_output_matches_committed_contract(tmp_path):
    result = main.ingest(SAMPLE)
    clean_path, _ = main.write_outputs(result, tmp_path)
    expected = (DATA / "expected" / "clean.csv").read_text(encoding="utf-8")
    assert clean_path.read_text(encoding="utf-8") == expected


def test_header_mismatch_fails_loudly(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("totally,wrong,header\n1,2,3\n", encoding="utf-8")
    try:
        main.ingest(bad)
        raise AssertionError("expected ValueError for header mismatch")
    except ValueError as exc:
        assert "header mismatch" in str(exc)
