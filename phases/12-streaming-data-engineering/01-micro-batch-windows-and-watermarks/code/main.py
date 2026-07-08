"""Micro-batch stream processing: tumbling windows, watermarks, late data.

Streaming's three hard ideas, minus the cluster:

* **Event time vs processing time** — when it HAPPENED vs when it ARRIVED.
  All correctness questions live in the gap between the two.
* **Tumbling windows** — fixed, non-overlapping buckets of event time
  (here: 60s). An event's window is pure arithmetic on its timestamp.
* **Watermark** — "I believe I have seen (almost) everything up to T" =
  max event time observed minus an allowed lateness. Windows entirely
  below the watermark are CLOSED (final, emittable); events arriving for
  closed windows are LATE and go to a side output instead of silently
  corrupting finalized aggregates.

The engine is deliberately a pure state machine: (state, batch) -> state,
which is what makes it unit-testable — and what real engines (Flink,
Spark Structured Streaming) are underneath the cluster management.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_BATCHES = LESSON_DIR / "data" / "sample" / "event_batches.json"

WINDOW_SECONDS = 60


@dataclass(frozen=True)
class Event:
    event_id: str
    user: str
    ts: datetime
    clicks: int

    @classmethod
    def from_dict(cls, d: dict) -> Event:
        return cls(d["event_id"], d["user"], datetime.fromisoformat(d["ts"]), d["clicks"])


@dataclass
class StreamState:
    """Everything the engine remembers between micro-batches."""

    open_windows: dict[str, dict[str, int]] = field(default_factory=dict)
    closed_windows: dict[str, dict[str, int]] = field(default_factory=dict)
    late_events: list[Event] = field(default_factory=list)
    max_event_time: datetime | None = None

    def watermark(self, allowed_lateness: timedelta) -> datetime | None:
        """Watermark = newest event time seen, minus the lateness allowance."""
        if self.max_event_time is None:
            return None
        return self.max_event_time - allowed_lateness


def window_key(ts: datetime, window_seconds: int = WINDOW_SECONDS) -> str:
    """Tumbling-window assignment is arithmetic: floor to the window start."""
    epoch = int(ts.timestamp())
    start = epoch - (epoch % window_seconds)
    return datetime.fromtimestamp(start).strftime("%H:%M:%S")


def window_end(key: str, base_date: datetime, window_seconds: int = WINDOW_SECONDS) -> datetime:
    h, m, s = map(int, key.split(":"))
    start = base_date.replace(hour=h, minute=m, second=s, microsecond=0)
    return start + timedelta(seconds=window_seconds)


def process_batch(
    state: StreamState,
    events: list[Event],
    allowed_lateness: timedelta = timedelta(seconds=30),
) -> StreamState:
    """One micro-batch through the state machine.

    Order inside the batch:
      1. route each event: closed window -> late side output, else aggregate
      2. advance the watermark with the batch's newest event time
      3. close every open window whose END is now below the watermark
    """
    for ev in events:
        key = window_key(ev.ts)
        if key in state.closed_windows:
            state.late_events.append(ev)  # too late: the window is final
            continue
        agg = state.open_windows.setdefault(key, {"events": 0, "clicks": 0})
        agg["events"] += 1
        agg["clicks"] += ev.clicks
        if state.max_event_time is None or ev.ts > state.max_event_time:
            state.max_event_time = ev.ts

    wm = state.watermark(allowed_lateness)
    if wm is not None:
        for key in sorted(state.open_windows):
            if window_end(key, wm) <= wm:
                state.closed_windows[key] = state.open_windows.pop(key)
    return state


def run_stream(
    batches: list[list[Event]],
    allowed_lateness: timedelta = timedelta(seconds=30),
) -> StreamState:
    """Fold every micro-batch through the state machine, then flush.

    The final flush closes remaining open windows — the batch-world
    equivalent of end-of-stream. In a truly continuous system these would stay
    open awaiting more data.
    """
    state = StreamState()
    for batch in batches:
        state = process_batch(state, batch, allowed_lateness)
    state.closed_windows.update(state.open_windows)  # end-of-stream flush
    state.open_windows = {}
    return state


def load_batches(path: Path = SAMPLE_BATCHES) -> list[list[Event]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [[Event.from_dict(e) for e in batch] for batch in raw["batches"]]


def render_results(state: StreamState) -> str:
    lines = ["window_start,events,clicks"]
    for key in sorted(state.closed_windows):
        agg = state.closed_windows[key]
        lines.append(f"{key},{agg['events']},{agg['clicks']}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lateness", type=int, default=30, help="allowed lateness (s)")
    args = parser.parse_args()

    state = run_stream(load_batches(), timedelta(seconds=args.lateness))
    print(render_results(state), end="")
    print(f"late events: {[e.event_id for e in state.late_events]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
