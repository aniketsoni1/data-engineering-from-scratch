"""PII scanner precision drills + lineage taint propagation."""

import importlib.util
import sys
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_15_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def kinds_for(findings, column):
    return {f.kind for f in findings if f.column == column}


def test_luhn_separates_real_card_shapes_from_random_digits():
    assert main.luhn_valid("4532015112830366")  # valid test number
    assert main.luhn_valid("4532 0151 1283 0366")  # separators tolerated
    assert not main.luhn_valid("4532015112830367")  # one digit off
    assert not main.luhn_valid("1234567890123456")  # 16 digits, not a card
    assert not main.luhn_valid("42")  # too short


def test_scan_finds_all_planted_pii_columns():
    findings = main.scan_csv()
    assert "email" in kinds_for(findings, "email")
    assert "phone" in kinds_for(findings, "phone")
    assert "ipv4" in kinds_for(findings, "signup_ip")
    assert "card_number" in kinds_for(findings, "card_number")
    assert "person_name" in kinds_for(findings, "full_name")


def test_scan_does_not_flag_clean_columns():
    findings = main.scan_csv()
    flagged = {f.column for f in findings}
    assert "plan" not in flagged
    assert "notes" not in flagged
    assert "user_id" not in flagged


def test_name_hint_plus_pattern_yields_high_confidence():
    findings = main.scan_csv()
    email = next(f for f in findings if f.column == "email" and f.kind == "email")
    assert email.confidence == "high" and email.name_hint


def test_random_digits_in_a_card_named_column_do_not_fire():
    # Name says card, values fail Luhn -> no card finding (precision!).
    findings = main.scan_column("card_number", ["1111222233334444", "9999888877776666"])
    assert not any(f.kind == "card_number" for f in findings)


def test_lineage_extraction_finds_targets_and_sources():
    edges = main.extract_lineage()
    assert edges["stg_signups"] == {"raw_signups"}
    assert edges["mart_plan_counts"] == {"stg_signups"}
    assert edges["mart_marketing_export"] == {"stg_signups", "mart_plan_counts"}


def test_taint_propagates_transitively_downstream():
    edges = main.extract_lineage()
    downstream = main.tainted_tables(edges, {"raw_signups"})
    assert downstream == {"stg_signups", "mart_plan_counts", "mart_marketing_export"}


def test_mermaid_output_matches_committed_contract():
    edges = main.extract_lineage()
    tainted = main.tainted_tables(edges, {"raw_signups"})
    rendered = main.render_mermaid(edges, tainted)
    expected = (DATA / "expected" / "lineage.mermaid").read_text(encoding="utf-8")
    assert rendered == expected
