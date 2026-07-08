---
title: A Mini dbt — SQL Models, refs, and Declarative Tests
phase: 09-dbt-style-transformations
lesson: 01-mini-dbt-model-runner
tags: [dbt, sql-models, dag, transformations, schema-tests]
tools: [python, duckdb, sql, yaml]
estimated_time_minutes: 150
difficulty: advanced
artifact: outputs/artifact.md
---

# A Mini dbt — SQL Models, refs, and Declarative Tests

dbt conquered analytics engineering with three ideas so simple they fit in one Python
file: models declare dependencies by *naming* each other, a DAG orders the runs, and
tests are YAML declarations compiled to SQL. This lesson builds all three from scratch.
After it, dbt (or SQLMesh, or any successor) stops being a magic CLI and becomes a set
of design decisions you can evaluate — and reimplement when a client can't install it.

## The real-world problem

Your team's transformations live in `transform_final_v3_REAL.sql`, 900 lines, executed
by a cron job that Karol maintains and only Karol understands. Last month someone
reordered two statements and the revenue mart silently built from a stale staging
table. There are no tests; correctness is checked by "does the dashboard look weird".
The industry's answer: break the monolith into **models** (one SELECT per concern),
declare dependencies **in the SQL itself** via `ref()`, let a runner order execution,
and attach **declarative tests** to every model. That is dbt's whole trick — and it is
buildable in an afternoon.

## Concepts

- **`{{ ref('name') }}`** does two jobs at once: at compile time it *is* the dependency
  graph (a regex finds them); at run time it resolves to the physical table name. One
  syntax, both problems.
- **The DAG** — models + their refs form a directed acyclic graph. Kahn's algorithm
  yields a valid run order and, crucially, *names the cycle* when someone creates one.
  Cycles are design bugs; they must fail at compile time with a readable error.
- **Materialization** — this runner does `CREATE OR REPLACE TABLE` (dbt's "table"
  strategy). Views and incremental strategies are the same idea with different
  CREATE statements (see `patterns/incremental-loads`).
- **Declarative tests** — `{type: unique, column: order_id}` compiles to a query
  returning *violating rows*; zero rows = pass. Four test types cover a shocking
  fraction of real data bugs: `not_null`, `unique`, `accepted_values`, `relationships`.
- **Staging vs marts** — staging models rename/type 1:1 with sources; marts hold
  business logic. The layering keeps every business definition in exactly one place.

## Build it

`code/main.py`, ~150 lines: `parse_refs` / `resolve_refs` (the regex), `build_dag` +
`topo_sort` (Kahn with deterministic tie-breaks and cycle errors), `load_seeds` (CSVs
become tables), `run_models` (materialize in order), `TEST_COMPILERS` +
`run_schema_tests` (YAML → SQL → pass/fail).

The project itself lives beside it: three models in `code/models/*.sql`, tests in
`code/models/schema.yml`, seeds in `data/sample/`.

```bash
cd phases/09-dbt-style-transformations/01-mini-dbt-model-runner/code
python main.py
```

## Use it

```text
run order : stg_customers → stg_orders → mart_customer_revenue
ok   stg_customers.customer_id not_null (violations=0)
...
tests: 10/10 passed
```

The best test in the suite sabotages the seeds — duplicates an order id and points it
at a customer that doesn't exist — and asserts the `unique` and `relationships` tests
*catch it*. Tests that have never seen a violation are decorations; this one is armed.

## Production considerations

- **This is a teaching skeleton — use real dbt/SQLMesh in production.** What transfers
  is the mental model: refs = DAG, tests = compiled SQL, staging/mart layering.
- **Test placement**: `unique`/`not_null` on every primary key of every model,
  `relationships` on every join key a mart depends on. Cheap to declare, priceless at
  2 a.m.
- **Deterministic ordering** (`sorted` tie-breaking in the topo sort) makes runs
  reproducible — the same discipline as every ORDER BY tiebreaker in phase 07.
- **Idempotent materializations**: `CREATE OR REPLACE` makes model runs rerun-safe;
  incremental models need the merge discipline from phase 08.
- **Keep business logic out of staging.** The moment `stg_orders` filters to completed
  orders, three marts inherit an invisible decision. Filters belong in marts, visibly.

## The artifact

`outputs/artifact.md` — a **SQL model project template**: directory layout, naming
rules, the four test declarations, and a PR review checklist for transformation code.

## Further reading

- dbt's own docs on ref() and tests (compare with your 150 lines)
- SQLMesh's take on the same problems (virtual environments, column-level lineage)
