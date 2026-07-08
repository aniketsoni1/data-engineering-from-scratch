"""Error handling & retries: taxonomy first, mechanics second.

The taxonomy IS the design:
    transient  (timeouts, 429/5xx, deadlocks)  -> retry with backoff+jitter
    permanent  (bad record, contract breach)   -> dead-letter, keep going
    systemic   (auth broken, disk full)        -> fail fast, page a human

Mechanics here: a @retry decorator (bounded, exception-filtered, injected
sleep) and a DeadLetterQueue that preserves the record + error + context.
Retrying a permanent error wastes the budget; dead-lettering a systemic
error hides an outage — classification is the senior skill.
"""

from __future__ import annotations

import functools
import json
import random
import time
from collections.abc import Callable
from pathlib import Path


class TransientError(Exception):
    """Worth retrying: the world may improve."""


class PermanentError(Exception):
    """Not worth retrying: this record/request can never succeed as-is."""


def retry(
    max_attempts: int = 3,
    base_delay: float = 0.2,
    multiplier: float = 2.0,
    jitter: float = 0.1,
    retry_on: tuple[type[Exception], ...] = (TransientError,),
    sleep: Callable[[float], None] = time.sleep,
    rng: random.Random | None = None,
):
    """Bounded exponential backoff with jitter, ONLY for retryable types."""
    rng = rng or random.Random(0)

    def decorate(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            delay = base_delay
            for attempt in range(1, max_attempts + 1):
                try:
                    return fn(*args, **kwargs)
                except retry_on:
                    if attempt == max_attempts:
                        raise
                    sleep(delay * (1 + jitter * (rng.random() * 2 - 1)))
                    delay *= multiplier
                # anything NOT in retry_on propagates immediately (fail fast)

        return wrapper

    return decorate


class DeadLetterQueue:
    """Failed records with full context — quarantine, not amnesia."""

    def __init__(self, path: Path):
        self.path = path

    def send(self, record: dict, error: Exception, stage: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {
                        "stage": stage,
                        "error_type": type(error).__name__,
                        "error": str(error),
                        "record": record,
                    },
                    sort_keys=True,
                )
                + "\n"
            )

    def entries(self) -> list[dict]:
        if not self.path.is_file():
            return []
        return [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines()]


def process_batch(
    records: list[dict],
    handler: Callable[[dict], dict],
    dlq: DeadLetterQueue,
    stage: str = "transform",
) -> list[dict]:
    """Batch semantics: permanent failures dead-letter; transient failures
    (after the handler's own retries) abort the batch — they'd fail everywhere."""
    out: list[dict] = []
    for record in records:
        try:
            out.append(handler(record))
        except PermanentError as exc:
            dlq.send(record, exc, stage)
    return out
