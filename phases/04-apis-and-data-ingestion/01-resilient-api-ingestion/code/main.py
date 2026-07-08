"""Resilient API ingestion: retries, backoff, pagination, checkpoints.

Design rule: the network is a dependency you INJECT, not a fact you assume.
`PagedClient` talks to any `Transport` — the real `RequestsTransport` in
production, a `FixtureTransport` (local JSON pages + programmable failures)
in tests and offline runs. Same client code, deterministic tests.

Output is bronze-style NDJSON: each record wrapped in an envelope carrying
fetch metadata (source, page, fetched_at) — provenance travels with data.
"""

from __future__ import annotations

import argparse
import json
import random
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import timezone
from pathlib import Path
from typing import Any, Protocol

LESSON_DIR = Path(__file__).resolve().parents[1]
FIXTURE_PAGES = LESSON_DIR / "data" / "sample" / "api_pages.json"

RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})


class IngestError(RuntimeError):
    """Raised when a page cannot be fetched within the retry budget."""


@dataclass(frozen=True)
class ApiResponse:
    """Minimal transport-agnostic response (status + parsed JSON body)."""

    status: int
    body: dict[str, Any]


class Transport(Protocol):
    """Anything that can serve a page of records."""

    def get(self, page: int) -> ApiResponse: ...


@dataclass(frozen=True)
class RetryPolicy:
    """Exponential backoff with a cap and optional deterministic jitter."""

    max_attempts: int = 4
    base_delay: float = 0.5
    multiplier: float = 2.0
    max_delay: float = 8.0
    jitter: float = 0.0  # 0 = deterministic (tests); ~0.2 in production

    def delays(self, rng: random.Random | None = None) -> Iterator[float]:
        """Delay before each RETRY (attempt 2..max_attempts)."""
        rng = rng or random.Random(0)
        delay = self.base_delay
        for _ in range(self.max_attempts - 1):
            jittered = delay * (1 + self.jitter * (rng.random() * 2 - 1))
            yield min(jittered, self.max_delay)
            delay *= self.multiplier


class FixtureTransport:
    """Serves committed JSON pages; can inject failures per (page, attempt).

    failures: {(page, attempt_number): status_code} — e.g. {(2, 1): 429}
    makes page 2 return 429 on its first attempt, then succeed.
    """

    def __init__(self, pages_file: Path = FIXTURE_PAGES, failures: dict | None = None):
        self._pages: list[list[dict[str, Any]]] = json.loads(
            pages_file.read_text(encoding="utf-8")
        )["pages"]
        self._failures = dict(failures or {})
        self._attempts: dict[int, int] = {}
        self.calls: int = 0

    def get(self, page: int) -> ApiResponse:
        self.calls += 1
        attempt = self._attempts.get(page, 0) + 1
        self._attempts[page] = attempt
        if (page, attempt) in self._failures:
            return ApiResponse(status=self._failures[(page, attempt)], body={})
        records = self._pages[page - 1] if 1 <= page <= len(self._pages) else []
        return ApiResponse(status=200, body={"page": page, "records": records})


class PagedClient:
    """Fetch all pages with retry/backoff and a resumable checkpoint.

    sleep is injected so tests measure the *sequence* of waits, not wall time.
    """

    def __init__(
        self,
        transport: Transport,
        policy: RetryPolicy = RetryPolicy(),
        sleep: Callable[[float], None] | None = None,
    ):
        self.transport = transport
        self.policy = policy
        self.sleep = sleep if sleep is not None else __import__("time").sleep
        self.waits: list[float] = []  # observed backoff (visible for tests/logs)

    def fetch_page(self, page: int) -> list[dict[str, Any]]:
        """One page with the full retry budget. Raises IngestError when spent."""
        delays = self.policy.delays()
        last_status = None
        for attempt in range(1, self.policy.max_attempts + 1):
            resp = self.transport.get(page)
            if resp.status == 200:
                return list(resp.body.get("records", []))
            last_status = resp.status
            if resp.status not in RETRYABLE_STATUSES:
                break  # 4xx contract errors: retrying cannot help
            try:
                wait = next(delays)
            except StopIteration:
                break
            self.waits.append(wait)
            self.sleep(wait)
        raise IngestError(
            f"page {page}: gave up after {attempt} attempts (last status {last_status})"
        )

    def fetch_all(self, checkpoint: Path | None = None) -> list[dict[str, Any]]:
        """All pages until an empty one; resumes after `checkpoint` if present."""
        start_page = 1
        records: list[dict[str, Any]] = []
        if checkpoint and checkpoint.is_file():
            state = json.loads(checkpoint.read_text(encoding="utf-8"))
            start_page = state["next_page"]
            records = state["records"]

        page = start_page
        while True:
            batch = self.fetch_page(page)
            if not batch:
                break  # empty page = end of collection (API contract)
            for r in batch:
                records.append({**r, "_page": page})
            page += 1
            if checkpoint:
                checkpoint.parent.mkdir(parents=True, exist_ok=True)
                checkpoint.write_text(
                    json.dumps({"next_page": page, "records": records}), encoding="utf-8"
                )
        return records


def write_envelopes(
    records: list[dict[str, Any]],
    out_path: Path,
    source: str,
    fetched_at: str,
) -> int:
    """Bronze rule: wrap, don't transform. Raw record + provenance envelope."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for r in records:
            envelope = {
                "source": source,
                "fetched_at": fetched_at,
                "page": r.get("_page"),
                "record": {k: v for k, v in r.items() if k != "_page"},
            }
            fh.write(json.dumps(envelope, separators=(",", ":"), sort_keys=True) + "\n")
    return len(records)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, default=Path(__file__).parent / "_workdir" / "stations.ndjson"
    )
    parser.add_argument("--fetched-at", default=None, help="override timestamp (tests/repro)")
    args = parser.parse_args()

    from datetime import datetime

    fetched_at = args.fetched_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    client = PagedClient(FixtureTransport())
    records = client.fetch_all()
    n = write_envelopes(records, args.out, source="fixture://stations", fetched_at=fetched_at)
    print(f"fetched {n} records in {client.transport.calls} calls → {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
