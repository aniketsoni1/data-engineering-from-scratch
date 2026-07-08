"""The pipeline's declarative data-quality engine (the phase-10 design, applied).

Reads config/quality_rules.yml, loads each dataset into DuckDB (parquet
globs or CSV), runs every check, and writes dual reports:
Markdown for humans, JSON for machines/CI artifacts.

Check errors (e.g. a column vanished) surface as FAILED results — the
engine never crashes on broken data; broken data is its whole job.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import duckdb
import yaml


def _load_sibling(name: str):
    """Self-contained sibling import: works under pytest, scripts, direct runs."""
    import importlib.util
    import sys as _sys
    from pathlib import Path as _Path

    key = f"umw_{name}"
    if key in _sys.modules:
        return _sys.modules[key]
    spec = importlib.util.spec_from_file_location(
        key, _Path(__file__).resolve().parent / f"{name}.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    _sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


utils = _load_sibling("utils")


@dataclass(frozen=True)
class CheckResult:
    dataset: str
    name: str
    severity: str
    passed: bool
    details: str

    @property
    def blocking(self) -> bool:
        return not self.passed and self.severity == "critical"


def _load_dataset(con: duckdb.DuckDBPyConnection, root: Path, ds: dict[str, Any]) -> None:
    path = (root / ds["path"]).as_posix()
    reader = {
        "parquet": f"read_parquet('{path}', hive_partitioning = true)",
        "csv": f"read_csv_auto('{path}', header = true)",
        "ndjson": f"read_ndjson_auto('{path}')",
    }[ds["format"]]
    con.execute(f"CREATE OR REPLACE TABLE {ds['name']} AS SELECT * FROM {reader}")


def _one(con: duckdb.DuckDBPyConnection, sql: str) -> float:
    return con.execute(sql).fetchone()[0] or 0


def _run_check(con: duckdb.DuckDBPyConnection, ds: str, check: dict[str, Any]) -> CheckResult:
    kind, sev = check["type"], check["severity"]
    if kind == "not_null":
        bad = sum(
            int(_one(con, f"SELECT COUNT(*) FROM {ds} WHERE {c} IS NULL")) for c in check["columns"]
        )
        return CheckResult(
            ds, f"not_null({','.join(check['columns'])})", sev, bad == 0, f"{bad} nulls"
        )
    if kind == "unique":
        col = check["column"]
        extra = int(_one(con, f"SELECT COUNT(*) - COUNT(DISTINCT {col}) FROM {ds}"))
        return CheckResult(ds, f"unique({col})", sev, extra == 0, f"{extra} duplicate keys")
    if kind == "accepted_values":
        col = check["column"]
        inlist = ", ".join(f"'{v}'" for v in check["values"])
        bad = int(_one(con, f"SELECT COUNT(*) FROM {ds} WHERE {col} NOT IN ({inlist})"))
        return CheckResult(
            ds, f"accepted_values({col})", sev, bad == 0, f"{bad} rows outside {check['values']}"
        )
    if kind == "row_count_between":
        n = int(_one(con, f"SELECT COUNT(*) FROM {ds}"))
        ok = check["min"] <= n <= check["max"]
        return CheckResult(
            ds, f"row_count_between({check['min']},{check['max']})", sev, ok, f"{n} rows"
        )
    if kind == "no_duplicate_rows":
        dups = int(
            _one(
                con,
                f"SELECT (SELECT COUNT(*) FROM {ds}) - "
                f"(SELECT COUNT(*) FROM (SELECT DISTINCT * FROM {ds}))",
            )
        )
        return CheckResult(ds, "no_duplicate_rows", sev, dups == 0, f"{dups} surplus rows")
    if kind == "schema":
        actual = [r[0] for r in con.execute(f"DESCRIBE {ds}").fetchall()]
        expected = check["columns"]
        ok = actual == expected
        return CheckResult(
            ds, "schema", sev, ok, "matches" if ok else f"drift: {actual} != {expected}"
        )
    if kind == "referential_integrity":
        col, ref, ref_col = check["column"], check["ref_dataset"], check["ref_column"]
        orphans = int(
            _one(
                con,
                f"SELECT COUNT(*) FROM {ds} c LEFT JOIN {ref} p "
                f"ON c.{col} = p.{ref_col} WHERE p.{ref_col} IS NULL",
            )
        )
        return CheckResult(
            ds,
            f"referential_integrity({col}->{ref}.{ref_col})",
            sev,
            orphans == 0,
            f"{orphans} orphans",
        )
    raise ValueError(f"unknown check type: {kind}")


def run_all(config: dict[str, Any], rules_file: Path | None = None) -> list[CheckResult]:
    rules_file = rules_file or utils.RULES_FILE
    spec = yaml.safe_load(rules_file.read_text(encoding="utf-8"))
    root = Path(config["root"])
    results: list[CheckResult] = []
    with duckdb.connect(":memory:") as con:
        for ds in spec["datasets"]:
            _load_dataset(con, root, ds)
        for ds in spec["datasets"]:
            for check in ds["checks"]:
                try:
                    results.append(_run_check(con, ds["name"], check))
                except Exception as exc:  # engine must report, never crash
                    results.append(
                        CheckResult(
                            ds["name"],
                            f"{check.get('type', '?')}(errored)",
                            check.get("severity", "critical"),
                            False,
                            f"{type(exc).__name__}: {str(exc).splitlines()[0][:120]}",
                        )
                    )
    return results


def write_reports(config: dict[str, Any], results: list[CheckResult]) -> tuple[Path, Path]:
    reports = utils.layer_dir(config, "reports")
    reports.mkdir(parents=True, exist_ok=True)
    passed = sum(r.passed for r in results)
    blocking = sum(r.blocking for r in results)

    lines = [
        "# Data Quality Report — urban-mobility-weather",
        "",
        f"*{passed}/{len(results)} checks passed — {blocking} critical failure(s).*",
        "",
        "| Status | Severity | Dataset | Check | Observed |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        mark = "✅" if r.passed else ("🛑" if r.severity == "critical" else "⚠️")
        lines.append(f"| {mark} | {r.severity} | {r.dataset} | `{r.name}` | {r.details} |")
    md = reports / "data_quality_report.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    js = reports / "data_quality_report.json"
    js.write_text(
        json.dumps(
            {
                "pipeline": config["pipeline"],
                "summary": {"total": len(results), "passed": passed, "critical_failures": blocking},
                "results": [asdict(r) for r in results],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return md, js
