import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "cap_gha", Path(__file__).parents[1] / "src" / "bus_factor.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)


def test_solo_dominated_project_has_bus_factor_one():
    bf = m.bus_factor({"maintainer": 90, "drive_by_1": 5, "drive_by_2": 5})
    assert bf.factor == 1
    assert bf.critical_set == ("maintainer",)
    assert bf.coverage == 0.9


def test_evenly_spread_project_needs_more_shoulders():
    bf = m.bus_factor({"a": 25, "b": 25, "c": 25, "d": 25})
    assert bf.factor == 2
    assert bf.coverage == 0.5


def test_threshold_is_configurable_and_validated():
    counts = {"a": 60, "b": 30, "c": 10}
    assert m.bus_factor(counts, threshold=0.9).factor == 2
    with pytest.raises(ValueError):
        m.bus_factor(counts, threshold=1.5)


def test_empty_history_reports_zero_not_crash():
    assert m.bus_factor({}) == m.BusFactor(0, (), 0.0)


def test_bots_are_stripped_before_flattery_sets_in():
    padded = {"human": 50, "dependabot[bot]": 200, "release[bot]": 100}
    cleaned = m.strip_bots(padded)
    assert cleaned == {"human": 50}
    assert m.bus_factor(cleaned).factor == 1
