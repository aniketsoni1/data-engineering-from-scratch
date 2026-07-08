import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "cap_weather", Path(__file__).parents[1] / "src" / "rain_elasticity.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)


def _days(spec):
    return [{"precip_mm": p, "trips": t} for p, t in spec]


def test_bucket_boundaries_are_left_inclusive():
    assert m.bucket_for(0.0) == "dry"
    assert m.bucket_for(0.1) == "drizzle"
    assert m.bucket_for(2.0) == "wet"
    with pytest.raises(ValueError):
        m.bucket_for(-1.0)


def test_rain_dents_ridership_with_enough_samples():
    daily = _days([(0.0, 1000), (0.0, 980), (0.05, 1020), (3.0, 700), (4.0, 650), (5.0, 720)])
    stats = {s.bucket: s for s in m.elasticity(daily)}
    assert stats["dry"].avg_trips == 1000.0
    assert stats["wet"].vs_dry_pct == -31.0


def test_thin_buckets_refuse_to_print_percentages():
    daily = _days([(0.0, 1000), (0.0, 980), (0.05, 1020), (20.0, 300)])
    stats = {s.bucket: s for s in m.elasticity(daily)}
    assert stats["downpour"].days == 1
    assert stats["downpour"].avg_trips is None
    assert stats["downpour"].vs_dry_pct is None


def test_every_bucket_always_reported_even_when_empty():
    stats = m.elasticity(_days([(0.0, 100)] * 3))
    assert [s.bucket for s in stats] == ["dry", "drizzle", "wet", "downpour"]
