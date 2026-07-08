"""Failure-mode tests: flaky transports, spent budgets, resumed checkpoints."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_04_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"


def make_client(failures=None, **policy_kw):
    transport = main.FixtureTransport(failures=failures)
    policy = main.RetryPolicy(**policy_kw) if policy_kw else main.RetryPolicy()
    return main.PagedClient(transport, policy, sleep=lambda s: None)


def test_backoff_sequence_is_exponential_and_capped():
    policy = main.RetryPolicy(max_attempts=5, base_delay=1.0, multiplier=2.0, max_delay=5.0)
    assert list(policy.delays()) == [1.0, 2.0, 4.0, 5.0]


def test_happy_path_fetches_all_pages_and_stops_on_empty():
    client = make_client()
    records = client.fetch_all()
    assert len(records) == 7  # 3+3+1 across three pages
    assert client.transport.calls == 4  # 3 data pages + 1 empty terminator
    assert {r["_page"] for r in records} == {1, 2, 3}


def test_retries_through_a_429_then_succeeds():
    client = make_client(failures={(2, 1): 429})
    records = client.fetch_all()
    assert len(records) == 7  # nothing lost
    assert client.waits == [0.5]  # exactly one backoff happened


def test_gives_up_after_budget_and_raises_ingest_error():
    client = make_client(failures={(1, 1): 500, (1, 2): 500, (1, 3): 500}, max_attempts=3)
    with pytest.raises(main.IngestError) as exc:
        client.fetch_all()
    assert "page 1" in str(exc.value)
    assert len(client.waits) == 2  # max_attempts-1 waits


def test_non_retryable_4xx_fails_fast_without_backoff():
    client = make_client(failures={(1, 1): 404})
    with pytest.raises(main.IngestError):
        client.fetch_all()
    assert client.waits == []  # no pointless retries on 404


def test_checkpoint_resume_skips_fetched_pages(tmp_path):
    ckpt = tmp_path / "checkpoint.json"
    # First run: fetch page 1, then die on page 2 (all attempts fail).
    dying = make_client(failures={(2, a): 503 for a in range(1, 5)})
    with pytest.raises(main.IngestError):
        dying.fetch_all(checkpoint=ckpt)
    assert json.loads(ckpt.read_text())["next_page"] == 2

    # Second run: healthy transport resumes at page 2 — page 1 never refetched.
    resumed = make_client()
    records = resumed.fetch_all(checkpoint=ckpt)
    assert len(records) == 7
    assert resumed.transport._attempts.get(1) is None


def test_envelopes_match_committed_contract(tmp_path):
    client = make_client()
    records = client.fetch_all()
    out = tmp_path / "stations.ndjson"
    n = main.write_envelopes(records, out, "fixture://stations", "2026-01-20T00:00:00Z")
    assert n == 7
    expected = (DATA / "expected" / "stations.ndjson").read_text(encoding="utf-8")
    assert out.read_text(encoding="utf-8") == expected
