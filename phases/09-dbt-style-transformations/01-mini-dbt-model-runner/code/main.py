"""A mini dbt: SQL models with {{ ref() }}, a DAG, and declarative tests.

What dbt actually does, reduced to its skeleton so you can see the bones:

1. **ref() resolution** — models declare dependencies by *naming* them;
   the runner extracts refs with a regex and replaces them with table names.
2. **DAG + topological sort** — dependencies run before dependents;
   cycles are detected and rejected with a readable error.
3. **Materialization** — each model becomes `CREATE OR REPLACE TABLE`.
4. **Schema tests** — YAML declarations compile to SQL that returns
   violating rows; zero rows = pass. (Phase 10 grows this into a full
   data-quality framework.)

After this lesson, dbt is no longer magic — it is this file, with a
decade of ergonomics on top.
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

import duckdb
import yaml

LESSON_DIR = Path(__file__).resolve().parents[1]
MODELS_DIR = Path(__file__).resolve().parent / "models"
SEEDS_DIR = LESSON_DIR / "data" / "sample"

REF_RE = re.compile(r"\{\{\s*ref\(\s*['\"](\w+)['\"]\s*\)\s*\}\}")


@dataclass(frozen=True)
class TestResult:
    model: str
    test: str
    column: str
    passed: bool
    failing_rows: int


def parse_refs(sql: str) -> list[str]:
    """Extract referenced model/seed names from {{ ref('name') }} calls."""
    return REF_RE.findall(sql)


def resolve_refs(sql: str) -> str:
    """Replace every ref() with the plain table name it points to."""
    return REF_RE.sub(lambda m: m.group(1), sql)


def load_models(models_dir: Path = MODELS_DIR) -> dict[str, str]:
    """model name -> raw SQL text, from <name>.sql files."""
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(models_dir.glob("*.sql"))}


def build_dag(models: dict[str, str]) -> dict[str, set[str]]:
    """model -> set of model-dependencies (seed refs are external, excluded)."""
    return {name: {ref for ref in parse_refs(sql) if ref in models} for name, sql in models.items()}


def topo_sort(dag: dict[str, set[str]]) -> list[str]:
    """Kahn's algorithm with deterministic (sorted) tie-breaking.

    Raises ValueError naming the cyclic models — a model DAG with a cycle
    is a design bug that must fail loudly at compile time, not at 2 a.m.
    """
    remaining = {n: set(deps) for n, deps in dag.items()}
    order: list[str] = []
    while remaining:
        ready = sorted(n for n, deps in remaining.items() if not deps)
        if not ready:
            raise ValueError(f"cycle detected among models: {sorted(remaining)}")
        for n in ready:
            order.append(n)
            del remaining[n]
        for deps in remaining.values():
            deps.difference_update(ready)
    return order


def load_seeds(con: duckdb.DuckDBPyConnection, seeds_dir: Path = SEEDS_DIR) -> list[str]:
    """CSV seeds become tables named after their files (raw_customers, ...)."""
    seeded = []
    for csv_path in sorted(seeds_dir.glob("*.csv")):
        con.execute(
            f"CREATE OR REPLACE TABLE {csv_path.stem} AS "
            f"SELECT * FROM read_csv_auto('{csv_path.as_posix()}', header = true)"
        )
        seeded.append(csv_path.stem)
    return seeded


def run_models(con: duckdb.DuckDBPyConnection, models_dir: Path = MODELS_DIR) -> list[str]:
    """Materialize every model in dependency order."""
    models = load_models(models_dir)
    order = topo_sort(build_dag(models))
    for name in order:
        con.execute(f"CREATE OR REPLACE TABLE {name} AS {resolve_refs(models[name])}")
    return order


# ---- declarative schema tests ------------------------------------------------
# Each entry compiles a test declaration into SQL returning VIOLATING rows.
TEST_COMPILERS = {
    "not_null": lambda m, t: f"SELECT COUNT(*) FROM {m} WHERE {t['column']} IS NULL",
    "unique": lambda m, t: (
        f"SELECT COALESCE(SUM(c) - COUNT(*), 0) FROM "
        f"(SELECT COUNT(*) AS c FROM {m} GROUP BY {t['column']})"
    ),
    "accepted_values": lambda m, t: (
        f"SELECT COUNT(*) FROM {m} WHERE {t['column']} NOT IN "
        f"({', '.join(repr(v) for v in t['values'])})"
    ),
    "relationships": lambda m, t: (
        f"SELECT COUNT(*) FROM {m} child LEFT JOIN {t['to']} parent "
        f"ON child.{t['column']} = parent.{t['to_column']} "
        f"WHERE parent.{t['to_column']} IS NULL AND child.{t['column']} IS NOT NULL"
    ),
}


def run_schema_tests(
    con: duckdb.DuckDBPyConnection, schema_file: Path = MODELS_DIR / "schema.yml"
) -> list[TestResult]:
    """Compile + execute every declared test; zero violating rows = pass."""
    spec = yaml.safe_load(schema_file.read_text(encoding="utf-8"))
    results: list[TestResult] = []
    for model, body in spec.get("models", {}).items():
        for test in body.get("tests", []):
            sql = TEST_COMPILERS[test["type"]](model, test)
            failing = int(con.execute(sql).fetchone()[0])
            results.append(
                TestResult(model, test["type"], test.get("column", ""), failing == 0, failing)
            )
    return results


def run_project(
    models_dir: Path = MODELS_DIR, seeds_dir: Path = SEEDS_DIR
) -> tuple[duckdb.DuckDBPyConnection, list[str], list[TestResult]]:
    """seed → run → test: the whole dbt loop. Caller owns the connection."""
    con = duckdb.connect(":memory:")
    load_seeds(con, seeds_dir)
    order = run_models(con, models_dir)
    results = run_schema_tests(con, models_dir / "schema.yml")
    return con, order, results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    con, order, results = run_project()
    print("run order :", " → ".join(order))
    failed = [r for r in results if not r.passed]
    for r in results:
        mark = "ok  " if r.passed else "FAIL"
        print(f"{mark} {r.model}.{r.column} {r.test} (violations={r.failing_rows})")
    print(f"tests: {len(results) - len(failed)}/{len(results)} passed")
    con.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
