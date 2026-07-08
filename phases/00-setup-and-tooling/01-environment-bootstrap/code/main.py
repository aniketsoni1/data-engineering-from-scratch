"""Environment doctor: prove a machine can run this repo's data stack.

Three layers of checking, from cheapest to most convincing:

1. interpreter  — Python version gate
2. dependencies — importable AND at least the minimum version
3. behaviour    — a tiny DuckDB ETL whose output must match a committed contract

Exit code 0 = healthy, 1 = at least one check failed.
"""

from __future__ import annotations

import argparse
import importlib
import sys
from dataclasses import dataclass
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_CSV = LESSON_DIR / "data" / "sample" / "orders_smoke.csv"
EXPECTED_CSV = LESSON_DIR / "data" / "expected" / "smoke_summary.csv"

#: Minimum interpreter for this curriculum (3.11 brought tomllib, better errors).
MIN_PYTHON: tuple[int, int] = (3, 11)

#: module name -> minimum version. Note: the *import* name, not the pip name.
REQUIRED_PACKAGES: dict[str, str] = {
    "duckdb": "1.0.0",
    "yaml": "5.0",
    "requests": "2.31.0",
}


@dataclass(frozen=True)
class CheckResult:
    """Outcome of a single environment check."""

    name: str
    passed: bool
    details: str


def parse_version(raw: str) -> tuple[int, ...]:
    """Parse '1.5.4' → (1, 5, 4), tolerating suffixes like '2.1.0rc1'.

    String comparison is a classic trap ('9' > '15'); versions must be
    compared as integer tuples.
    """
    parts: list[int] = []
    for chunk in raw.split(".")[:3]:
        digits = ""
        for ch in chunk:
            if not ch.isdigit():
                break
            digits += ch
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def check_python(version: tuple[int, int, int] | None = None) -> CheckResult:
    """Layer 1: interpreter gate. ``version`` is injectable for tests."""
    found = version if version is not None else sys.version_info[:3]
    passed = tuple(found[:2]) >= MIN_PYTHON
    return CheckResult(
        name=f"python >= {MIN_PYTHON[0]}.{MIN_PYTHON[1]}",
        passed=passed,
        details=f"found {'.'.join(map(str, found))}",
    )


def check_package(module: str, minimum: str) -> CheckResult:
    """Layer 2: import the module and enforce a minimum version."""
    try:
        mod = importlib.import_module(module)
    except ImportError:
        return CheckResult(f"{module} >= {minimum}", False, "not importable — is it installed?")
    raw = getattr(mod, "__version__", "0")
    passed = parse_version(raw) >= parse_version(minimum)
    return CheckResult(
        name=f"{module} >= {minimum}",
        passed=passed,
        details=f"found {raw}" + ("" if passed else " (too old — upgrade)"),
    )


def smoke_etl(csv_path: Path) -> list[tuple[str, float]]:
    """Layer 3: a miniature end-to-end job — read, aggregate, sort.

    Uses an in-memory DuckDB database so the check is side-effect free.
    """
    import duckdb  # imported lazily so layer-2 failures report cleanly first

    query = """
        SELECT category, ROUND(SUM(amount), 2) AS total_amount
        FROM read_csv_auto(?, header = true)
        GROUP BY category
        ORDER BY category
    """
    with duckdb.connect(":memory:") as con:
        rows = con.execute(query, [str(csv_path)]).fetchall()
    return [(str(cat), float(total)) for cat, total in rows]


def load_expected(expected_csv: Path) -> list[tuple[str, float]]:
    """Read the committed output contract (category,total_amount)."""
    lines = expected_csv.read_text(encoding="utf-8").strip().splitlines()[1:]
    out: list[tuple[str, float]] = []
    for line in lines:
        cat, total = line.split(",")
        out.append((cat, float(total)))
    return out


def run_doctor(
    sample_csv: Path = SAMPLE_CSV, expected_csv: Path = EXPECTED_CSV
) -> list[CheckResult]:
    """Run all three layers and return every result (never short-circuits:
    an on-call engineer wants the full damage report, not the first error)."""
    results = [check_python()]
    results += [check_package(m, v) for m, v in REQUIRED_PACKAGES.items()]

    try:
        actual = smoke_etl(sample_csv)
        expected = load_expected(expected_csv)
        passed = actual == expected
        details = (
            f"{len(actual)} categories, totals match expected contract"
            if passed
            else f"MISMATCH: got {actual}, expected {expected}"
        )
        results.append(CheckResult("smoke etl", passed, details))
    except Exception as exc:  # a doctor never crashes; it reports
        results.append(CheckResult("smoke etl", False, f"raised {type(exc).__name__}: {exc}"))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", type=Path, default=SAMPLE_CSV)
    parser.add_argument("--expected", type=Path, default=EXPECTED_CSV)
    args = parser.parse_args()

    results = run_doctor(args.sample, args.expected)
    for r in results:
        print(f"{'ok  ' if r.passed else 'FAIL'} {r.name:<28} ({r.details})")
    healthy = all(r.passed for r in results)
    print(f"environment: {'HEALTHY' if healthy else 'BROKEN'}")
    return 0 if healthy else 1


if __name__ == "__main__":
    raise SystemExit(main())
