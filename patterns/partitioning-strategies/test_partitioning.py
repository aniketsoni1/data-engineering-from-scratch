import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("pattern_part", Path(__file__).parent / "example.py")
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)

# One year of events: 500 GB, 365 days, 40 countries, 24 hours.
CARD = {"date": 365, "country": 40, "hour": 24}
TOTAL_MB = 500 * 1024


def test_daily_alone_is_too_coarse_at_this_volume():
    # 500 GB / 365 ≈ 1402 MB per partition — above the 1 GB ceiling.
    plan = m.evaluate_plan(TOTAL_MB, ("date",), CARD)
    assert plan.partition_count == 365
    assert plan.avg_partition_mb > 1024
    assert plan.verdict == "too-coarse"


def test_date_country_hits_the_sweet_spot():
    plan = m.evaluate_plan(TOTAL_MB, ("date", "country"), CARD)
    assert plan.partition_count == 365 * 40
    assert plan.verdict == "good"  # ≈ 35 MB per partition


def test_date_country_hour_is_small_files_disease():
    plan = m.evaluate_plan(TOTAL_MB, ("date", "country", "hour"), CARD)
    assert plan.verdict == "too-fine"  # ≈ 1.5 MB per partition


def test_best_plan_prefers_finest_good_candidate():
    best = m.best_plan(
        TOTAL_MB, [("date",), ("date", "country"), ("date", "country", "hour")], CARD
    )
    assert best.keys == ("date", "country")


def test_no_viable_candidate_fails_with_the_verdict_list():
    with pytest.raises(ValueError, match="no candidate"):
        m.best_plan(4, [("date", "country", "hour")], CARD)  # 4 MB total → hopeless


def test_pruning_ratio_quantifies_the_payoff():
    plan = m.evaluate_plan(TOTAL_MB, ("date",), CARD)
    assert m.pruning_ratio(plan, CARD["date"], 7) == round(7 / 365, 4)
