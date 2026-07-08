"""Idempotent pipelines: the reusable core (generalized from phase 05).

Three primitives, composable into any batch job:

  atomic_replace(path, bytes)   readers see old or new, never partial
  RunLedger                     append-only NDJSON: every run, every action
  idempotent_run(...)           the skip/write decision with fingerprints

If you adopt ONE pattern from this directory, adopt this one.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


def fingerprint(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_replace(path: Path, data: bytes) -> None:
    """tmp + os.replace: the safe-write primitive (same-filesystem atomic)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


@dataclass
class RunLedger:
    """Append-only audit log; never rewritten, only appended."""

    path: Path

    def entries(self) -> list[dict]:
        if not self.path.is_file():
            return []
        return [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines()]

    def append(self, **entry) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")

    def last_success_fingerprint(self, partition: str) -> str | None:
        for e in reversed(self.entries()):
            if e["partition"] == partition and e["action"] == "written":
                return e["fingerprint"]
        return None


def idempotent_run(
    partition: str,
    input_bytes: bytes,
    output_path: Path,
    transform: Callable[[bytes], bytes],
    ledger: RunLedger,
    force: bool = False,
) -> str:
    """The decision core: skip when (same input AND output exists), else
    transform + atomic replace + ledger. Returns the action taken."""
    fp = fingerprint(input_bytes)
    if not force and output_path.is_file() and ledger.last_success_fingerprint(partition) == fp:
        ledger.append(partition=partition, action="skipped", fingerprint=fp)
        return "skipped"
    atomic_replace(output_path, transform(input_bytes))
    ledger.append(partition=partition, action="written", fingerprint=fp)
    return "written"
