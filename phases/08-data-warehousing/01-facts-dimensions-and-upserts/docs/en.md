---
title: Facts, Dimensions & Upserts
phase: 08-data-warehousing
lesson: 01-facts-dimensions-and-upserts
tags: [warehousing, upserts, scd1, surrogate-keys, unknown-member]
tools: [duckdb, sql, python]
estimated_time_minutes: 120
difficulty: intermediate
artifact: outputs/artifact.md
---

# Facts, Dimensions & Upserts

Lesson 02-01 designed the star; this lesson *operates* one. Designing a schema is a
whiteboard exercise — loading it every night, through customer upgrades, unknown SKUs,
and accidental double-runs, is where warehouses earn their reputation (or lose it).

## The real-world problem

Day 1: four orders load cleanly. Day 2 brings all three classic loading problems at
once: Ada upgraded from gold to *platinum* (her dimension row must change — but if her
key changes, her Day-1 history detaches). A brand-new customer appears (needs a fresh
key, exactly one). And an order references `SKU-404`, a product the reference feed has
never heard of (drop it and revenue is wrong; block the load and nothing ships tonight).
Then, because it is a Tuesday, someone reruns Day 1 by accident. A correct loader
shrugs at all four events. That loader is this lesson.

## Concepts

- **SCD Type 1 upsert** — overwrite changed attributes in place, no history kept.
  The two-step dance: `UPDATE … WHERE attributes differ`, then `INSERT … WHERE natural
  key unseen`. The surrogate key is *never* touched — that is the whole point of
  having it. (Type 2, which keeps history, is in `patterns/slowly-changing-dimensions`.)
- **The UNKNOWN member** — a permanent dimension row with key `-1`. Facts that cannot
  resolve a dimension attach to it via `COALESCE(p.product_key, -1)`. The order's
  *label* is unknown; its *revenue* is not. Totals stay right while the data bug gets
  fixed, and the fix is one dimension insert away from self-healing.
- **Idempotent fact loads** — `DELETE WHERE batch_key = ? ; INSERT …` makes the batch
  its own transaction boundary: reruns replace, never double. (This is lesson 05-01's
  partition-overwrite, wearing SQL clothes.)
- **Sequences for keys** — `nextval('seq_customer_key')` mints keys in exactly one
  place. Two jobs computing `MAX(key)+1` concurrently is the classic split-brain bug.

## Build it

`code/main.py` walks the nightly cycle: `connect` (DDL + UNKNOWN member, both
idempotent), `load_products` (insert-if-absent reference load), `stage_batch`,
`upsert_dim_customer` (the SCD1 two-step), `load_fact` (delete-then-insert +
UNKNOWN fallback).

```bash
cd phases/08-data-warehousing/01-facts-dimensions-and-upserts/code
python main.py
```

## Use it

The tests are the operations drill — run them and read what each proves:

- Ada's tier flips to platinum **while her key stays identical** (history intact).
- `SKU-404`'s order lands on the UNKNOWN member: 3 fact rows, $55 preserved.
- Day 1 loaded twice yields 4 rows and $454.00 — not 8 and $908.
- Total revenue across both days is exactly $664.00: the parity check that catches
  almost every loading bug eventually.

The final-state contracts live in `data/expected/` — regenerate them only when you
*intend* to change loading semantics, and let the diff tell the story in review.

## Production considerations

- **MERGE vs delete-insert**: engines with a real `MERGE` (Snowflake, BigQuery,
  Databricks) make the upsert one statement; the semantics you must reason about are
  identical. Delete-insert stays the portable, explainable baseline.
- **UNKNOWN-member monitoring**: alert when `product_key = -1` exceeds a threshold —
  it is your earliest signal that a reference feed broke (phase 10 wires this rule).
- **Late dimensions self-heal**: when SKU-404 finally arrives, either reprocess the
  affected batch dates or run a repointing UPDATE; both are cheap because facts never
  dropped.
- **Concurrency**: one writer per dimension. If two loaders must run, serialize key
  minting behind the sequence/transaction, never `MAX()+1`.
- **Decimal for money.** The fact stores `DECIMAL(12,2)`. Binary floats round pennies;
  auditors notice pennies.

## The artifact

`outputs/artifact.md` — the **Warehouse Load Runbook**: the nightly order of
operations, the SCD decision table, UNKNOWN-member policy, and the parity queries to
run after every load.

## Further reading

- Kimball, *The Data Warehouse Toolkit*, ch. 19 (ETL subsystems)
- `patterns/slowly-changing-dimensions` and `patterns/idempotent-pipelines` in this repo
