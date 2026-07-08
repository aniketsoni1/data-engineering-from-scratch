"""Format tests: schema discipline, size ordering, cross-format parity."""

import importlib.util
import sys
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_03_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def test_load_events_enforces_declared_schema():
    table = main.load_events()
    assert table.schema.equals(main.EVENTS_SCHEMA)
    assert table.num_rows == 1500


def test_convert_all_produces_three_formats(tmp_path):
    paths = main.convert_all(main.SAMPLE_CSV, tmp_path)
    assert set(paths) == {"csv", "jsonl", "parquet"}
    assert all(p.stat().st_size > 0 for p in paths.values())


def test_parquet_is_much_smaller_than_csv(tmp_path):
    paths = main.convert_all(main.SAMPLE_CSV, tmp_path)
    stats = {s.fmt: s for s in main.size_report(paths)}
    assert stats["parquet"].size_bytes < 0.6 * stats["csv"].size_bytes


def test_jsonl_pays_the_repeated_key_tax(tmp_path):
    paths = main.convert_all(main.SAMPLE_CSV, tmp_path)
    stats = {s.fmt: s for s in main.size_report(paths)}
    assert stats["jsonl"].size_bytes > stats["csv"].size_bytes


def test_same_query_same_answer_across_all_formats(tmp_path):
    paths = main.convert_all(main.SAMPLE_CSV, tmp_path)
    answers = {fmt: main.summarize(p, fmt) for fmt, p in paths.items()}
    assert len(set(answers.values())) == 1, f"formats disagree: {answers}"


def test_summary_matches_committed_contract(tmp_path):
    paths = main.convert_all(main.SAMPLE_CSV, tmp_path)
    rows, users, total = main.summarize(paths["parquet"], "parquet")
    expected_line = (
        (DATA / "expected" / "roundtrip_summary.csv")
        .read_text(encoding="utf-8")
        .strip()
        .splitlines()[1]
    )
    e_rows, e_users, e_total = expected_line.split(",")
    assert (rows, users, total) == (int(e_rows), int(e_users), float(e_total))


def test_parquet_anatomy_reports_zstd_and_stats(tmp_path):
    paths = main.convert_all(main.SAMPLE_CSV, tmp_path)
    anatomy = main.parquet_anatomy(paths["parquet"])
    assert anatomy["num_rows"] == 1500
    assert anatomy["compression"] == "ZSTD"
    assert anatomy["has_column_stats"] is True
