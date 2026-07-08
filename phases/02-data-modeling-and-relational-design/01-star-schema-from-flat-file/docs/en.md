---
title: Star Schema from a Flat File
phase: 02-data-modeling-and-relational-design
lesson: 01-star-schema-from-flat-file
tags: [data-modeling, star-schema, dimensional-modeling, surrogate-keys]
tools: [python, duckdb, sql]
estimated_time_minutes: 120
difficulty: intermediate
artifact: outputs/artifact.md
---

# Star Schema from a Flat File

Analysts love one big table until it betrays them: a customer renames, and suddenly the
same person is two people; a product price changes, and history rewrites itself. This
lesson takes the world's most common raw input — a wide, denormalized extract — and
refactors it into the industry's most durable analytical shape: a **star schema**.

## The real-world problem

Your company's order system exports a flat CSV: every row repeats the customer's name,
city, product name, category, and price next to the order facts. BI dashboards read it
directly. Then three things happen in one week: a customer moves cities (all their
history "moves" too), someone asks "how many *distinct* customers bought in January?"
(count-distinct over a 100M-row table), and a product is renamed (year-over-year
comparisons silently break). The fix for all three is the same modeling move:
**separate the things (dimensions) from the events (facts).**

## Concepts

- **Fact table** — one row per business event (an order line), holding *measures*
  (quantity, amount) and *foreign keys* to dimensions. Long and thin.
- **Dimension tables** — one row per thing (customer, product, date), holding
  descriptive attributes. Short and wide, endlessly reused across facts.
- **Surrogate keys** — meaningless integers minted by the warehouse. Natural keys
  (emails, SKUs) change, get reused, or leak PII; surrogate keys never do. They also make
  slowly-changing dimensions possible later (pattern: `patterns/slowly-changing-dimensions`).
- **The date dimension** — dates deserve a table too: pre-computed year/month/day-of-week
  turn "revenue by weekday" into a join instead of a function call in every query.
- **Grain** — the sentence you must be able to say before writing any SQL:
  *"one fact row = one order line."* Every modeling bug is a grain bug wearing a costume.

## Build it

`code/main.py` performs the refactor in DuckDB with plain SQL (each statement is a
module-level constant — read them, they are the lesson):

1. `load_flat()` reads `data/sample/flat_sales.csv` into a `raw_sales` table.
2. `build_dimensions()` creates `dim_customer`, `dim_product`, `dim_date` with
   `ROW_NUMBER() OVER (ORDER BY natural_key)` surrogate keys — deterministic on
   deterministic input, which keeps this lesson testable.
3. `build_fact()` joins raw rows back to the dimensions to swap natural keys for
   surrogate keys, producing `fact_orders`.
4. `verify_star()` proves the refactor lossless: fact row count equals source row count,
   total revenue matches to the cent, and **zero orphan foreign keys** exist.
5. `export_star()` writes the four tables to CSV, ordered, for the expected-output tests.

```bash
cd phases/02-data-modeling-and-relational-design/01-star-schema-from-flat-file/code
python main.py --outdir _workdir
```

## Use it

After the build, ask the three questions that hurt before:

```sql
-- distinct customers in January: now a count over a 4-row dimension join
SELECT COUNT(DISTINCT c.customer_key)
FROM fact_orders f JOIN dim_date d USING (date_key)
JOIN dim_customer c USING (customer_key)
WHERE d.month = 1;

-- revenue by weekday: attribute lookup, not per-row date math
SELECT d.day_name, SUM(f.amount) FROM fact_orders f
JOIN dim_date d USING (date_key) GROUP BY 1 ORDER BY 2 DESC;
```

A rename now touches one dimension row; history keeps its key. That's the entire economic
argument for dimensional modeling, in one UPDATE statement.

## Production considerations

- **Grain declarations go in the model's docs** and into tests: `COUNT(*)` of fact =
  `COUNT(*)` of source at the same grain, every load.
- **Referential integrity is a data quality check, not a constraint you hope for.**
  Columnar warehouses rarely enforce FKs; you must assert "zero orphans" yourself
  (phase 10 turns this into a declarative rule).
- **Surrogate keys must be minted in exactly one place.** Two jobs assigning keys to the
  same dimension is a split-brain incident waiting to happen.
- **Don't over-normalize dimensions** (snowflaking): storage is cheap, joins at query
  time are not free, and analysts hate five-table hops for a category name.
- **Conformed dimensions** — one `dim_customer` shared by orders, tickets, and payments
  facts — are what make company-wide metrics addable. Guard their definitions jealously.

## The artifact

`outputs/artifact.md` — a **dimensional modeling decision sheet**: grain worksheet, fact
vs dimension litmus tests, surrogate key rules, and the verification SQL trio to run
after every model change.

## Further reading

- Ralph Kimball, *The Data Warehouse Toolkit* (the canon)
- DuckDB window functions — https://duckdb.org/docs/sql/window_functions
