---
title: "CSV vs JSON vs Parquet: the Format Showdown"
phase: 03-file-formats-and-storage
lesson: 01-csv-json-parquet-showdown
tags: [file-formats, parquet, arrow, columnar, compression]
tools: [python, pyarrow, duckdb]
estimated_time_minutes: 90
difficulty: beginner
artifact: outputs/artifact.md
---

# CSV vs JSON vs Parquet: the Format Showdown

Storage format is the highest-leverage decision nobody makes consciously. Teams inherit
CSV from exports, JSON from APIs, and only meet Parquet when the cloud bill or the query
latency forces the question. This lesson converts one dataset through all three formats
and measures what actually changes — size, schema, and how much data a query must touch.

## The real-world problem

Your clickstream lands as CSV: 1,500 events today, 150 million next year. An analyst asks
for "average value by event type" and the query engine reads *every byte of every column*
to answer a question about two columns. Meanwhile a mobile team consumes the same data as
JSON, roughly doubling storage because every record repeats every key name. The platform
bill grows linearly with a decision nobody remembers making. Format choice is a
performance, cost, and correctness decision — and it is testable.

## Concepts

- **Row vs columnar layout.** CSV/JSON store rows together; Parquet stores each column's
  values together. Analytics touch few columns of many rows — columnar means reading
  2 of 4 columns costs ~half the I/O, not all of it.
- **Schema on write vs schema on read.** Parquet embeds names, types, and nullability;
  CSV re-negotiates types on every read (as lesson 01-01 proved painfully).
- **Encodings + compression.** Columns of similar values compress brilliantly:
  dictionary encoding turns repeated strings (`page_view` × 300) into small integers,
  then zstd squeezes the rest. JSON pays the opposite tax: key names repeated per row.
- **Row groups & statistics.** Parquet files are chunked into row groups carrying
  min/max stats per column — engines skip whole chunks without reading them
  (the same idea partitioning scales up in phase 06).
- **Arrow** is the in-memory columnar twin of Parquet-on-disk: one type system,
  zero-copy interchange between pandas, DuckDB, Polars, and friends.

## Build it

`code/main.py`:

1. `load_events()` reads the CSV through an **explicit Arrow schema** (timestamps as
   `timestamp[s]`, ids as `int32` — no auto-guessing at the storage boundary).
2. `convert_all()` writes `events.jsonl` and `events.parquet` (zstd, dictionary-encoded).
3. `size_report()` measures the three files.
4. `summarize()` runs the *same aggregation through DuckDB against each format* —
   one engine, three formats, provably identical answers.
5. `parquet_anatomy()` opens the file's metadata: row groups, encodings, compression —
   the parts of Parquet that make engines fast.

```bash
cd phases/03-file-formats-and-storage/01-csv-json-parquet-showdown/code
python main.py --outdir _workdir
```

## Use it

Typical output (sizes vary slightly by library version):

```text
format       bytes   vs csv
csv         44,328    1.00x
jsonl       96,000    2.17x   ← keys repeated per record
parquet     13,500    0.30x   ← columnar + dictionary + zstd
summary parity across formats: OK
```

The `summarize()` parity check is the important habit: **a format migration is only done
when the same query returns the same answer from both formats.** The committed contract
in `data/expected/roundtrip_summary.csv` locks that answer down.

## Production considerations

- **Parquet for analytics at rest; CSV/JSON only at the edges** (partner exports, APIs).
  Convert once, at ingestion — exactly where lesson 01-01 typed the data.
- **Explicit schemas at boundaries.** Auto-inference on 5 rows of sample data has ruined
  many Mondays; declare types where data enters your platform.
- **Compression choice**: zstd is the modern default (ratio + speed); snappy when
  CPU-bound readers dominate; avoid gzip for hot analytical data (unsplittable, slow).
- **Row group sizing matters at scale**: too small → metadata overhead; too big → poor
  skipping. Engines default sensibly; revisit only with profiling evidence.
- **Small-files disease**: a million 20KB Parquet files is slower than a thousand 20MB
  ones. Compaction is a real pipeline stage (phase 06 revisits this).

## The artifact

`outputs/artifact.md` — a **format decision matrix + migration checklist**: which format
for which workload, and the parity-check SQL to run before deleting the old copies.

## Further reading

- Parquet format spec — https://parquet.apache.org/docs/
- Arrow columnar format — https://arrow.apache.org/docs/format/Columnar.html
- DuckDB "Querying Parquet" — https://duckdb.org/docs/data/parquet/overview
