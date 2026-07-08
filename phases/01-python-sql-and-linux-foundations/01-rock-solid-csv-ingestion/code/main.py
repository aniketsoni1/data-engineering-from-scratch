"""Rock-solid CSV ingestion: parse what you can, quarantine the rest.

Pipeline edge pattern:
    bytes → text (codec detection) → rows (dialect sniffing)
          → typed rows (schema coercion) → clean.csv + rejects.csv

Never crashes on malformed data; crashes loudly on *structural* problems
(missing file, wrong header) because those mean the producer broke the contract.
"""

from __future__ import annotations

import argparse
import csv
import io
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

LESSON_DIR = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = LESSON_DIR / "data" / "sample" / "messy_orders.csv"

CANDIDATE_DELIMITERS = ",;|\t"

#: Target schema for the orders feed: column -> logical type.
ORDERS_SCHEMA: dict[str, str] = {
    "order_id": "int",
    "customer": "str",
    "quantity": "int",
    "unit_price": "float",
    "order_date": "date",
}

#: Accept the batch only if rejects stay under this ratio.
MAX_REJECT_RATIO = 0.5


@dataclass(frozen=True)
class Reject:
    """A quarantined row: where it was, why it failed, what it looked like."""

    line_no: int
    reason: str
    raw: str


@dataclass
class IngestResult:
    rows: list[dict[str, Any]] = field(default_factory=list)
    rejects: list[Reject] = field(default_factory=list)
    codec: str = "utf-8"
    delimiter: str = ","

    @property
    def reject_ratio(self) -> float:
        total = len(self.rows) + len(self.rejects)
        return len(self.rejects) / total if total else 0.0

    @property
    def accepted(self) -> bool:
        return self.reject_ratio <= MAX_REJECT_RATIO


def detect_encoding(raw: bytes) -> tuple[str, str]:
    """Decode strictly as UTF-8; fall back to Latin-1 (which always decodes).

    Latin-1 maps every byte to a character, so it never raises — that makes it
    a safe last resort and a dangerous default. We log which codec won so
    mojibake is diagnosable.
    """
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("latin-1"), "latin-1"


def sniff_delimiter(text: str) -> str:
    """Guess the delimiter; deterministic count-based fallback when Sniffer balks."""
    sample = text[:4096]
    try:
        return csv.Sniffer().sniff(sample, delimiters=CANDIDATE_DELIMITERS).delimiter
    except csv.Error:
        # Fallback: most frequent candidate in the header line wins; ties → comma.
        header = sample.splitlines()[0] if sample.splitlines() else ""
        counts = {d: header.count(d) for d in CANDIDATE_DELIMITERS}
        best = max(counts, key=lambda d: counts[d])
        return best if counts[best] > 0 else ","


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


_CONVERTERS: dict[str, Callable[[str], Any]] = {
    "int": int,
    "float": float,
    "str": lambda v: v,
    "date": _parse_date,
}


def coerce_row(
    raw_fields: list[str], schema: dict[str, str], line_no: int
) -> tuple[dict[str, Any] | None, Reject | None]:
    """Coerce one raw row to the schema. Returns (typed_row, None) or (None, reject)."""
    columns = list(schema)
    if len(raw_fields) != len(columns):
        return None, Reject(
            line_no,
            f"expected {len(columns)} fields, got {len(raw_fields)}",
            ",".join(raw_fields),
        )
    typed: dict[str, Any] = {}
    for col, value in zip(columns, raw_fields):
        kind = schema[col]
        try:
            typed[col] = _CONVERTERS[kind](value.strip())
        except (ValueError, KeyError):
            return None, Reject(
                line_no,
                f"field {col!r}: could not parse {value.strip()!r} as {kind}",
                ",".join(raw_fields),
            )
    return typed, None


def ingest(path: Path, schema: dict[str, str] = ORDERS_SCHEMA) -> IngestResult:
    """Full ingestion: detect codec, sniff dialect, enforce header, coerce rows."""
    text, codec = detect_encoding(path.read_bytes())
    delimiter = sniff_delimiter(text)
    result = IngestResult(codec=codec, delimiter=delimiter)

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    header: list[str] | None = None
    for line_no, fields in enumerate(reader, start=1):
        if not fields or all(not f.strip() for f in fields):
            continue  # blank line — structural noise, not data
        if header is None:
            header = [h.strip() for h in fields]
            expected = list(schema)
            if header != expected:
                # Wrong header = broken contract = fail loudly, not quietly.
                raise ValueError(f"header mismatch: expected {expected}, got {header}")
            continue
        row, reject = coerce_row(fields, schema, line_no)
        if row is not None:
            result.rows.append(row)
        elif reject is not None:
            result.rejects.append(reject)
    if header is None:
        raise ValueError(f"{path.name}: file is empty — no header found")
    return result


def write_outputs(result: IngestResult, outdir: Path) -> tuple[Path, Path]:
    """Write clean.csv (typed, normalized) and rejects.csv (the quarantine)."""
    outdir.mkdir(parents=True, exist_ok=True)
    clean_path = outdir / "clean.csv"
    rejects_path = outdir / "rejects.csv"

    with clean_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(ORDERS_SCHEMA)
        for row in result.rows:
            writer.writerow([row[c] for c in ORDERS_SCHEMA])

    with rejects_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["line_no", "reason", "raw"])
        for r in result.rejects:
            writer.writerow([r.line_no, r.reason, r.raw])

    return clean_path, rejects_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--outdir", type=Path, default=Path(__file__).parent / "_workdir")
    args = parser.parse_args()

    result = ingest(args.input)
    write_outputs(result, args.outdir)
    print(
        f"codec={result.codec} delimiter={result.delimiter!r} rows={len(result.rows)} "
        f"rejects={len(result.rejects)} reject_ratio={result.reject_ratio:.1%}"
    )
    for r in result.rejects:
        print(f"reject line {r.line_no}: {r.reason}")
    if not result.accepted:
        print("BATCH REJECTED: reject ratio above threshold — did the producer change format?")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
