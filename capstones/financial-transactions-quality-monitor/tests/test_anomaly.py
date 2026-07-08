import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "cap_finq", Path(__file__).parents[1] / "src" / "anomaly.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)

NORMAL_WEEK = [1000.0, 1050.0, 980.0, 1020.0, 990.0, 1010.0]


def test_normal_volume_scores_ok():
    s = m.score("volume", 1005.0, NORMAL_WEEK)
    assert s.verdict == "ok" and abs(s.zscore) < 1


def test_the_million_dollar_day_gets_flagged():
    s = m.score("volume", 5000.0, NORMAL_WEEK)
    assert s.verdict == "block" and s.zscore > 6


def test_warm_up_reports_honestly_instead_of_guessing():
    s = m.score("volume", 1000.0, [1000.0, 1001.0])
    assert s.verdict == "warming-up" and s.zscore is None


def test_zero_variance_history_handles_both_cases():
    flat = [100.0] * 6
    assert m.score("amount", 100.0, flat).verdict == "ok"
    assert m.score("amount", 101.0, flat).verdict == "block"  # any deviation from flat
