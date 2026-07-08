"""The pyramid, layer by layer — each test labeled with its level."""

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_14_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"
AS_OF = date(2026, 6, 1)


# ---------- L1: unit tests — pure functions, no IO --------------------------


def test_l1_active_on_boundary_semantics():
    rows = [
        {
            "sub_id": "a",
            "plan": "pro",
            "mrr": 1.0,
            "started_at": date(2026, 6, 1),
            "cancelled_at": None,
        },  # starts today → active
        {
            "sub_id": "b",
            "plan": "pro",
            "mrr": 1.0,
            "started_at": date(2026, 6, 2),
            "cancelled_at": None,
        },  # starts tomorrow → not yet
        {
            "sub_id": "c",
            "plan": "pro",
            "mrr": 1.0,
            "started_at": date(2026, 1, 1),
            "cancelled_at": date(2026, 6, 1),
        },  # cancels today → inactive
    ]
    active = main.active_on(rows, AS_OF)
    assert [r["sub_id"] for r in active] == ["a"]


def test_l1_mrr_by_plan_is_sorted_and_rounded():
    rows = [
        {"plan": "b", "mrr": 0.1},
        {"plan": "a", "mrr": 0.2},
        {"plan": "b", "mrr": 0.2},
    ]
    mart = main.mrr_by_plan(rows)
    assert [m["plan"] for m in mart] == ["a", "b"]
    assert mart[1] == {"plan": "b", "subscriptions": 2, "mrr": 0.3}  # no float dust


# ---------- L2: component test — one stage, real files, tmp dirs -------------


def test_l2_pipeline_end_to_end_against_fixture(tmp_path):
    out = tmp_path / "mart.csv"
    mart = main.run_pipeline(main.SAMPLE_CSV, AS_OF, out)
    assert out.is_file()
    assert [m["plan"] for m in mart] == ["basic", "enterprise", "pro"]
    assert sum(m["subscriptions"] for m in mart) == 6  # 8 subs, 2 cancelled by June


# ---------- L3: data tests — invariants + golden file ------------------------


def test_l3_row_conservation_accounts_for_every_input():
    rows = main.parse_subscriptions(main.SAMPLE_CSV)
    active = main.active_on(rows, AS_OF)
    main.assert_row_conservation(
        inputs=len(rows), kept=len(active), filtered=len(rows) - len(active)
    )
    with pytest.raises(AssertionError, match="row leak"):
        main.assert_row_conservation(inputs=10, kept=6, filtered=3)


def test_l3_key_uniqueness_and_non_negativity():
    rows = main.parse_subscriptions(main.SAMPLE_CSV)
    main.assert_unique_key(rows, "sub_id")
    mart = main.mrr_by_plan(main.active_on(rows, AS_OF))
    main.assert_non_negative(mart, "mrr")
    with pytest.raises(AssertionError, match="duplicate key"):
        main.assert_unique_key(rows + [rows[0]], "sub_id")


def test_l3_output_matches_reviewed_golden(tmp_path):
    out = tmp_path / "mart.csv"
    main.run_pipeline(main.SAMPLE_CSV, AS_OF, out)
    main.assert_matches_golden(out, DATA / "expected" / "mrr_by_plan_2026-06-01.csv")


def test_l3_golden_drift_produces_actionable_error(tmp_path):
    out = tmp_path / "mart.csv"
    main.run_pipeline(main.SAMPLE_CSV, AS_OF, out)
    out.write_text(out.read_text().replace("29.0", "28.0"), encoding="utf-8")
    with pytest.raises(AssertionError, match="drifted from golden"):
        main.assert_matches_golden(out, DATA / "expected" / "mrr_by_plan_2026-06-01.csv")


# ---------- L4 note: the workflow layer is .github/workflows/ci.yml ----------
# It runs THIS file on every push — the pyramid's top is the repo's CI itself.


def test_l4_ci_workflow_actually_runs_pytest():
    ci = Path(__file__).resolve().parents[5] / ".github" / "workflows" / "ci.yml"
    assert ci.is_file(), "ci.yml missing — the pyramid has no top"
    assert "pytest" in ci.read_text(encoding="utf-8")
