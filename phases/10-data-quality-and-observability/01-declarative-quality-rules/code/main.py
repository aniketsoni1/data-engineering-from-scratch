"""A declarative data-quality engine in ~180 lines.

Rules live in YAML (data), the engine lives here (code), reports come out
as Markdown for humans and JSON for machines. This is the Great
Expectations / dbt-tests / Soda idea at 1:1000 scale — build it once and
every vendor tool becomes 'this, plus ergonomics'.

Check types: not_null, unique, accepted_values, row_count_between,
freshness, no_duplicate_rows, schema, referential_integrity.
Severity: critical (gates the pipeline) vs warn (reported only).
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

import duckdb
import yaml

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_DIR = LESSON_DIR / "data" / "sample"
RULES_FILE = SAMPLE_DIR / "rules.yml"

#: Freshness needs "today". Injectable so tests and reports are deterministic.
DEFAULT_AS_OF = date(2026, 6, 5)


@dataclass(frozen=True)
class CheckResult:
    dataset: str
    check: str
    severity: str
    passed: bool
    observed: str  # human-readable evidence ("2 nulls in amount", …)

    @property
    def blocking(self) -> bool:
        return not self.passed and self.severity == "critical"


def _q(con: duckdb.DuckDBPyConnection, sql: str) -> int | float:
    return con.execute(sql).fetchone()[0]


def _load(con: duckdb.DuckDBPyConnection, name: str, base: Path, path: str) -> None:
    con.execute(
        f"CREATE OR REPLACE TABLE {name} AS "
        f"SELECT * FROM read_csv_auto('{(base / path).as_posix()}', header = true)"
    )


# --- one small function per check type: the whole framework is this table ---


def check_not_null(con, ds, spec) -> CheckResult:
    bad = sum(int(_q(con, f"SELECT COUNT(*) FROM {ds} WHERE {c} IS NULL")) for c in spec["columns"])
    return CheckResult(
        ds,
        f"not_null({', '.join(spec['columns'])})",
        spec["severity"],
        bad == 0,
        f"{bad} null values",
    )


def check_unique(con, ds, spec) -> CheckResult:
    col = spec["column"]
    extra = int(_q(con, f"SELECT COUNT(*) - COUNT(DISTINCT {col}) FROM {ds}"))
    return CheckResult(
        ds, f"unique({col})", spec["severity"], extra == 0, f"{extra} duplicate keys"
    )


def check_accepted_values(con, ds, spec) -> CheckResult:
    col, values = spec["column"], spec["values"]
    inlist = ", ".join(f"'{v}'" for v in values)
    bad = int(_q(con, f"SELECT COUNT(*) FROM {ds} WHERE {col} NOT IN ({inlist})"))
    return CheckResult(
        ds, f"accepted_values({col})", spec["severity"], bad == 0, f"{bad} rows outside {values}"
    )


def check_row_count_between(con, ds, spec) -> CheckResult:
    n = int(_q(con, f"SELECT COUNT(*) FROM {ds}"))
    ok = spec["min"] <= n <= spec["max"]
    return CheckResult(
        ds, f"row_count_between({spec['min']}, {spec['max']})", spec["severity"], ok, f"{n} rows"
    )


def check_freshness(con, ds, spec, as_of: date) -> CheckResult:
    col = spec["column"]
    newest = con.execute(f"SELECT MAX(CAST({col} AS DATE)) FROM {ds}").fetchone()[0]
    age = (as_of - newest).days if newest else 10**6
    ok = age <= spec["max_age_days"]
    return CheckResult(
        ds,
        f"freshness({col} <= {spec['max_age_days']}d)",
        spec["severity"],
        ok,
        f"newest is {age} days old (as of {as_of})",
    )


def check_no_duplicate_rows(con, ds, spec) -> CheckResult:
    # total rows minus distinct full rows = number of surplus duplicate rows
    dups = int(
        _q(
            con,
            f"SELECT (SELECT COUNT(*) FROM {ds}) - "
            f"(SELECT COUNT(*) FROM (SELECT DISTINCT * FROM {ds}))",
        )
    )
    return CheckResult(
        ds, "no_duplicate_rows", spec["severity"], dups == 0, f"{dups} surplus duplicate rows"
    )


def check_schema(con, ds, spec) -> CheckResult:
    actual = [r[0] for r in con.execute(f"DESCRIBE {ds}").fetchall()]
    expected = spec["columns"]
    ok = actual == expected
    return CheckResult(
        ds,
        "schema(exact columns)",
        spec["severity"],
        ok,
        "matches" if ok else f"drift: expected {expected}, got {actual}",
    )


def check_referential_integrity(con, ds, spec) -> CheckResult:
    col, ref_ds, ref_col = spec["column"], spec["ref_dataset"], spec["ref_column"]
    orphans = int(
        _q(
            con,
            f"SELECT COUNT(*) FROM {ds} c LEFT JOIN {ref_ds} p "
            f"ON c.{col} = p.{ref_col} WHERE p.{ref_col} IS NULL",
        )
    )
    return CheckResult(
        ds,
        f"referential_integrity({col} -> {ref_ds}.{ref_col})",
        spec["severity"],
        orphans == 0,
        f"{orphans} orphan rows",
    )


def run_rules(
    rules_file: Path = RULES_FILE, data_dir: Path | None = None, as_of: date = DEFAULT_AS_OF
) -> list[CheckResult]:
    """Load every dataset, run every declared check, return all results."""
    data_dir = data_dir or rules_file.parent
    spec = yaml.safe_load(rules_file.read_text(encoding="utf-8"))
    results: list[CheckResult] = []
    with duckdb.connect(":memory:") as con:
        for ds in spec["datasets"]:
            _load(con, ds["name"], data_dir, ds["path"])
        for ds in spec["datasets"]:
            for check in ds["checks"]:
                kind = check["type"]
                # A check that ERRORS (e.g. its column vanished in a schema
                # drift) must surface as a failed result, never crash the
                # engine: the report is most needed exactly when data breaks.
                try:
                    if kind == "freshness":
                        results.append(check_freshness(con, ds["name"], check, as_of))
                    else:
                        fn = {
                            "not_null": check_not_null,
                            "unique": check_unique,
                            "accepted_values": check_accepted_values,
                            "row_count_between": check_row_count_between,
                            "no_duplicate_rows": check_no_duplicate_rows,
                            "schema": check_schema,
                            "referential_integrity": check_referential_integrity,
                        }[kind]
                        results.append(fn(con, ds["name"], check))
                except Exception as exc:
                    results.append(
                        CheckResult(
                            ds["name"],
                            f"{kind}(errored)",
                            check.get("severity", "critical"),
                            False,
                            f"check raised {type(exc).__name__}: {str(exc).splitlines()[0][:120]}",
                        )
                    )
    return results


def render_markdown(results: list[CheckResult], as_of: date) -> str:
    """Human report: summary counts, then one table row per check."""
    passed = sum(r.passed for r in results)
    blocking = [r for r in results if r.blocking]
    lines = [
        "# Data Quality Report",
        "",
        f"*As of {as_of} — {passed}/{len(results)} checks passed, "
        f"{len(blocking)} critical failure(s).*",
        "",
        "| Status | Severity | Dataset | Check | Observed |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        mark = "✅" if r.passed else ("🛑" if r.severity == "critical" else "⚠️")
        lines.append(f"| {mark} | {r.severity} | {r.dataset} | `{r.check}` | {r.observed} |")
    return "\n".join(lines) + "\n"


def write_reports(
    results: list[CheckResult], outdir: Path, as_of: date = DEFAULT_AS_OF
) -> tuple[Path, Path]:
    outdir.mkdir(parents=True, exist_ok=True)
    md = outdir / "quality_report.md"
    js = outdir / "quality_report.json"
    md.write_text(render_markdown(results, as_of), encoding="utf-8")
    js.write_text(
        json.dumps(
            {
                "as_of": as_of.isoformat(),
                "summary": {
                    "total": len(results),
                    "passed": sum(r.passed for r in results),
                    "critical_failures": sum(r.blocking for r in results),
                },
                "results": [asdict(r) for r in results],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return md, js


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rules", type=Path, default=RULES_FILE)
    parser.add_argument("--outdir", type=Path, default=Path(__file__).parent / "_workdir")
    parser.add_argument("--strict", action="store_true", help="exit 1 on critical failures")
    args = parser.parse_args()

    results = run_rules(args.rules)
    md, js = write_reports(results, args.outdir)
    for r in results:
        print(
            f"{'ok  ' if r.passed else 'FAIL'} [{r.severity:^8}] {r.dataset}: {r.check} — {r.observed}"
        )
    blocking = [r for r in results if r.blocking]
    print(f"reports: {md}, {js}")
    return 1 if (blocking and args.strict) else 0


if __name__ == "__main__":
    raise SystemExit(main())
