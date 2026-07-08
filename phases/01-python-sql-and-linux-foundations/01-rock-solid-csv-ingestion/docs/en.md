---
title: Rock-Solid CSV Ingestion
phase: 01-python-sql-and-linux-foundations
lesson: 01-rock-solid-csv-ingestion
tags: [python, csv, ingestion, encodings, error-handling]
tools: [python, csv, duckdb]
estimated_time_minutes: 90
difficulty: beginner
artifact: outputs/artifact.md
---

# Rock-Solid CSV Ingestion

CSV is the cockroach of data formats: unkillable, everywhere, and never quite what the
spec says. Most of a junior data engineer's first year is spent discovering the ways a
"simple CSV" can lie. This lesson builds an ingester that survives all the common lies —
and quarantines the rest instead of crashing.

## The real-world problem

A partner exports "daily orders" as CSV. Monday's file is UTF-8 with commas. Wednesday's
is Latin-1 because someone opened it in old Excel. Friday's has semicolons, a blank line,
a row missing a column, and `"N/A"` where a price should be. Your naive
`pd.read_csv()` pipeline crashes at 2 a.m., the on-call pages you, and the fix is always
the same: handle *that* corner case. The right move is to stop playing whack-a-mole and
write an ingester with an explicit policy: **parse what you can, quarantine what you
can't, and never crash on data.**

## Concepts

- **Encoding detection by trial**: decode as UTF-8 first (strict), fall back to Latin-1
  (which never fails, because every byte is valid Latin-1 — that is also its danger:
  it can silently produce mojibake, so log which codec won).
- **Dialect sniffing**: `csv.Sniffer` guesses the delimiter from a sample; ambiguous
  samples raise, so you need a deterministic fallback (count candidate delimiters).
- **Schema coercion at the edge**: convert every field to its target type *at ingestion*,
  not deep inside transforms. Failures become structured **rejects** with a row number
  and reason — a quarantine table, the single most useful debugging asset in ingestion.
- **The good/reject split**: a batch is *accepted* when the reject ratio stays under a
  threshold. 3 bad rows in a million is noise; 30% bad rows means the producer changed
  the format and the batch must fail loudly.

## Build it

`code/main.py` builds up four layers, each independently testable:

1. `detect_encoding(raw: bytes)` — strict UTF-8 attempt, Latin-1 fallback, returns
   `(text, codec_used)`.
2. `sniff_delimiter(text)` — `csv.Sniffer` restricted to `,;|\t`, with a
   count-based fallback when the sniffer throws.
3. `coerce_row(row, schema, line_no)` — applies `int` / `float` / `str` / `date`
   converters; returns either a typed row or a `Reject(line_no, reason, raw)`.
4. `ingest(path, schema)` — orchestrates 1-3, skips blank lines, enforces the header,
   and returns `IngestResult(rows, rejects, codec, delimiter)` plus writer helpers that
   emit `clean.csv` and `rejects.csv`.

```bash
cd phases/01-python-sql-and-linux-foundations/01-rock-solid-csv-ingestion/code
python main.py --input ../data/sample/messy_orders.csv --outdir _workdir
```

## Use it

The sample file hides five traps: a semicolon delimiter, a blank line, a short row, a
non-numeric price, and a bad date. Ingesting it yields 6 clean rows and 3 rejects, each
reject carrying *why* it was rejected:

```text
codec=utf-8 delimiter=';' rows=6 rejects=3 reject_ratio=33.3%
reject line 4: expected 5 fields, got 4
reject line 6: field 'unit_price': could not parse 'N/A' as float
reject line 9: field 'order_date': could not parse '2026-13-01' as date
```

Compare `_workdir/clean.csv` to `data/expected/clean.csv` — byte-identical. That file is
the lesson's data contract, and the tests enforce it.

## Production considerations

- **Never silently drop rows.** Rejects go to a quarantine location with the batch id;
  producers get a report. Silent drops become "why is revenue down 2%?" three weeks later.
- **Reject-ratio circuit breaker**: accept a batch only under a threshold (this lesson
  defaults to 50%); above it, fail the run — the format probably changed.
- **Log the codec and delimiter you detected.** When ingestion behaves oddly, the first
  question is "what did we detect?"; make the answer greppable.
- **Prefer real schemas downstream**: the moment data is typed, land it in Parquet or a
  database. CSV should exist only at the edges of your platform.
- **At scale**, this exact pattern is what tools like DuckDB's `read_csv(..., store_rejects=true)`
  or Spark's `badRecordsPath` give you. Build it once by hand and those options stop
  being magic flags.

## The artifact

`outputs/artifact.md` — the **CSV Ingestion Defense Checklist**: every trap in this lesson
plus a dozen more from the field, as a pre-launch review list for any file-based feed.

## Further reading

- RFC 4180 (and how little of the real world follows it)
- DuckDB CSV auto-detection docs — https://duckdb.org/docs/data/csv/auto_detection
- "Falsehoods programmers believe about CSVs"
