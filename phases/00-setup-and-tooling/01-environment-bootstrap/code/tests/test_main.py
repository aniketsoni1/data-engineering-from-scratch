"""Tests for the environment doctor — pass and fail paths, no mocks needed."""

import importlib.util
import sys
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_00_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def test_parse_version_numeric_not_lexicographic():
    # '9' > '15' as strings — the parser must compare numbers.
    assert main.parse_version("15.0.0") > main.parse_version("9.9.9")
    assert main.parse_version("2.1.0rc1") == (2, 1, 0)


def test_check_python_passes_on_modern_interpreter():
    assert main.check_python((3, 12, 1)).passed


def test_check_python_fails_below_floor():
    result = main.check_python((3, 9, 18))
    assert not result.passed
    assert "3.9.18" in result.details


def test_check_package_found_and_new_enough():
    assert main.check_package("duckdb", "0.1.0").passed


def test_check_package_missing_module_reports_cleanly():
    result = main.check_package("definitely_not_a_real_pkg_xyz", "1.0")
    assert not result.passed
    assert "not importable" in result.details


def test_smoke_etl_matches_expected_contract():
    actual = main.smoke_etl(DATA / "sample" / "orders_smoke.csv")
    expected = main.load_expected(DATA / "expected" / "smoke_summary.csv")
    assert actual == expected


def test_run_doctor_reports_every_check_even_after_failure(tmp_path):
    # Point the smoke ETL at a nonexistent file: doctor must not crash,
    # and must still report the interpreter/package checks.
    results = main.run_doctor(tmp_path / "missing.csv")
    names = [r.name for r in results]
    assert "smoke etl" in names
    smoke = next(r for r in results if r.name == "smoke etl")
    assert not smoke.passed
    assert len(results) >= 4  # python + 3 packages + smoke
