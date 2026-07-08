"""SLO arithmetic pinned against a hand-readable run ledger."""

import importlib.util
import sys
from pathlib import Path

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_17_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def health_of(name):
    return next(h for h in main.evaluate_all() if h.pipeline == name)


def test_percentile_nearest_rank_semantics():
    assert main.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    assert main.percentile([1, 2, 3, 4], 50) == 2
    assert main.percentile([], 95) == 0.0


def test_freshness_counts_only_successful_runs():
    # weather_hourly's last two runs FAILED; freshness anchors on the 25th's success.
    weather = health_of("weather_hourly")
    assert weather.freshness_hours is not None
    assert 32 <= weather.freshness_hours <= 34  # ~32.96h before as_of
    assert not weather.freshness_ok  # SLO is 26h → breached


def test_success_rate_and_budget_burn_orders_daily():
    orders = health_of("orders_daily")
    assert orders.success_rate == round(7 / 8, 3)  # 1 failure in 8 runs
    # budget = 15%; failure rate = 12.5%; burn = 83.3%
    assert orders.budget_burn_pct == 83.3
    assert orders.success_rate_ok


def test_p95_catches_the_slow_run_that_the_mean_hides():
    orders = health_of("orders_daily")
    # Six ~8-min runs + one 21.4-min run: p95 lands on the outlier.
    assert orders.duration_p95_min > 20
    assert not orders.duration_ok  # SLO: 15 min


def test_status_rollup_tiers():
    assert health_of("orders_daily").status == "at-risk"  # burn 83% + slow p95
    assert health_of("weather_hourly").status == "breached"  # freshness broken
    assert health_of("stale_feed").status == "breached"  # 9 days old vs 48h SLO


def test_stale_feed_breaches_on_freshness_despite_perfect_success_rate():
    stale = health_of("stale_feed")
    assert stale.success_rate == 1.0
    assert not stale.freshness_ok
    assert stale.status == "breached"  # green runs, dead data — freshness wins


def test_status_page_matches_committed_contract():
    healths = main.evaluate_all()
    rendered = main.render_status_page(healths, "2026-06-27T08:00:00Z")
    expected = (DATA / "expected" / "status_page.md").read_text(encoding="utf-8")
    assert rendered == expected
