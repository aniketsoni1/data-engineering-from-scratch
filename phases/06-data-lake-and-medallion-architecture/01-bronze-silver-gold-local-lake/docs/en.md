---
title: "Bronze, Silver, Gold: a Medallion Lake on Your Laptop"
phase: 06-data-lake-and-medallion-architecture
lesson: 01-bronze-silver-gold-local-lake
tags: [medallion, data-lake, bronze-silver-gold, partitioning, parquet]
tools: [python, duckdb, parquet]
estimated_time_minutes: 120
difficulty: intermediate
artifact: outputs/artifact.md
---

# Bronze, Silver, Gold: a Medallion Lake on Your Laptop

"Medallion architecture" sounds like enterprise theater until you watch a team without
one try to answer *"can we reprocess last quarter?"* The honest answer is usually no —
the raw data was transformed in place and the original is gone. This lesson builds the
full three-layer lake, small enough to read in one sitting, real enough that every layer
contract is enforced by a test.

## The real-world problem

An IoT vendor pushes sensor readings. Their gateway occasionally re-sends corrected
values (the same sensor+timestamp arrives twice, the later fetch being right), sometimes
sends nulls, and once a quarter changes something without telling you. Your first
pipeline parsed, fixed, and aggregated in one script that wrote over its own input.
Then a bug was found in the dedup logic — and there was nothing left to reprocess *from*.
The medallion layout is the institutional answer: keep the raw truth immutable (bronze),
derive a clean version you can always rebuild (silver), and serve small opinionated
answers (gold).

## Concepts

- **Bronze — the recovery story.** Raw records verbatim, wrapped in provenance envelopes
  (lesson 04-01), append-only, partitioned by *ingest* date. The test suite literally
  fingerprints bronze and proves downstream rebuilds never mutate a byte of it.
- **Silver — the single version of clean.** Typed, deduplicated, conformed Parquet,
  partitioned by *event* date (queries filter on when things happened, not when you
  fetched them — this distinction is the most common lake design bug).
- **Gold — one mart, one question.** Small, ordered, human-readable. Dashboards read
  gold, never silver; analysts stop re-implementing dedup logic in every notebook.
- **Hive partitioning** (`reading_date=2026-03-01/`) is the lake's index: engines prune
  directories by name before opening a single file — lesson 03's row-group skipping,
  scaled up to the filesystem.
- **Latest-fetch-wins dedup**: `ROW_NUMBER() OVER (PARTITION BY key ORDER BY fetched_at
  DESC) = 1` — the canonical correction-handling idiom (phase 07 goes deeper).

## Build it

`code/main.py` is four functions, one per idea:

1. `bronze_ingest` — copies raw NDJSON under `bronze/…/ingest_date=…/`. No parsing, no
   judgment. Even the null-temperature record lands: judgment belongs in silver, where
   it can be re-run when judgment improves.
2. `build_silver` — one DuckDB `COPY (SELECT …) TO … PARTITION_BY (reading_date)`
   statement: type casts, latest-fetch-wins dedup, null policy, event-date partitioning.
3. `build_gold` — daily climate per sensor, ordered, as a CSV humans can diff.
4. `lake_fingerprint` — SHA-256 over a whole layer; the immutability proof.

```bash
cd phases/06-data-lake-and-medallion-architecture/01-bronze-silver-gold-local-lake/code
python main.py
```

## Use it

The sample feed contains 14 bronze records → 11 silver rows (2 superseded duplicates +
1 null dropped) → 5 gold rows. Verify the interesting one: sensor `S-101` at
`08:00` first arrived as an absurd `99.9 °C`, then was corrected to `21.7`. Query silver
and you will find only the correction survived — and the gold average is sane because
of it. The committed contract `data/expected/daily_sensor_climate.csv` locks the whole
cascade down: change any layer's logic and the diff appears in review.

## Production considerations

- **Bronze retention is a policy, not an accident.** Keep it as long as reprocessing
  matters (often years); it is cheap Parquet/NDJSON in cold storage.
- **Silver rebuilds must be boring.** Because bronze is immutable and silver logic is
  deterministic SQL, `build_silver()` is safe to run any number of times (test-proven
  here). That is your schema-bug recovery plan.
- **Partition by what queries filter on** — usually event date. Partitioning by ingest
  date at silver level makes every dashboard scan everything.
- **Partition count discipline**: aim for partitions ≥ tens of MB. Daily × sensor-type is
  fine; daily × sensor-id would be small-files disease (lesson 03-01).
- **Gold is a product**: named for the question it answers, owned, documented, quality-
  checked (phase 10 wires rules onto exactly these tables).

## The artifact

`outputs/artifact.md` — the **Lake Layout Standard**: directory conventions, layer
contracts, naming rules, and the "which layer does this belong in?" decision table your
team will argue about exactly once.

## Further reading

- Databricks' original medallion architecture writeup
- DuckDB partitioned writes — https://duckdb.org/docs/data/partitioning/partitioned_writes
- `patterns/partitioning-strategies` in this repo
