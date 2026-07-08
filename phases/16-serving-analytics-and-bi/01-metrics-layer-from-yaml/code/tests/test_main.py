"""Metrics layer: compilation, validation, hand-checked values, exports."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_16_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def test_compiler_produces_grouped_ordered_sql():
    spec = main.load_definitions()
    sql = main.compile_metric(spec, "net_revenue", ["region"])
    assert "GROUP BY region" in sql and "ORDER BY region" in sql
    assert "SUM(revenue) - SUM(refunds)" in sql


def test_unknown_metric_and_illegal_dimension_fail_loudly():
    spec = main.load_definitions()
    with pytest.raises(main.UnknownMetricError, match="known:"):
        main.compile_metric(spec, "revenue_ish")
    with pytest.raises(main.DimensionNotAllowedError, match="not allowed"):
        main.compile_metric(spec, "web_revenue", ["channel"])  # filtered metric


def test_net_revenue_by_region_matches_hand_calculation():
    rows = dict(main.run_metric("net_revenue", ["region"]))
    # Hand-summed from the CSV: eu revenue 21643.00 - refunds 390.75, etc.
    assert rows["eu"] == 21252.25
    assert rows["us"] == 29620.25


def test_ratio_metric_is_weighted_not_average_of_averages():
    (total_aov,) = main.run_metric("avg_order_value")[0]
    rows = main.run_metric("net_revenue")[0][0], main.run_metric("total_orders")[0][0]
    assert total_aov == round(rows[0] / rows[1], 2)  # SUM/SUM, not AVG of AOVs


def test_baked_in_filter_restricts_to_web_channel():
    (web_total,) = main.run_metric("web_revenue")[0]
    assert web_total == 4180.50 + 6220.00 + 3790.00 + 7015.25 + 4525.75 + 6699.50


def test_exports_match_committed_contract(tmp_path):
    paths = main.export_all(tmp_path)
    expected = (DATA / "expected" / "metrics_summary.csv").read_text(encoding="utf-8")
    assert paths["csv"].read_text(encoding="utf-8") == expected
    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert set(payload) == {
        "total_revenue",
        "net_revenue",
        "total_orders",
        "avg_order_value",
        "web_revenue",
    }


def test_dashboard_renders_every_metric(tmp_path):
    dash = main.render_dashboard(tmp_path)
    html = dash.read_text(encoding="utf-8")
    for name in ("net_revenue", "avg_order_value", "web_revenue"):
        assert name in html
    assert html.count('class="card"') == 5
