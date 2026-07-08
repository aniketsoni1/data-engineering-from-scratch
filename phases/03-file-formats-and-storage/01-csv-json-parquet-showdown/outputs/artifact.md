# Artifact — Storage Format Decision Matrix & Migration Checklist

## Decision matrix

| Workload | Pick | Why |
|---|---|---|
| Analytics at rest (lake, warehouse staging) | **Parquet + zstd** | columnar reads, stats-based skipping, schema travels with data |
| Cross-tool in-memory interchange | **Arrow** | zero-copy between pandas/DuckDB/Polars |
| API payloads, event transport | **JSON/NDJSON** | ubiquitous, streaming-friendly; convert on landing |
| Partner file exchange (they insist) | **CSV** | universal; wrap with lesson 01-01's ingestion defenses |
| Config, small reference data | YAML/CSV | human-diffable in code review |
| Avoid for new analytical data | XML, Excel, gzip'd CSV | unsplittable / untyped / slow |

Rules of thumb:
- Data crosses a system boundary → row format is fine. Data sits and gets queried → columnar.
- If a human must eyeball it in a PR → keep it textual and small.
- Declare schemas explicitly at every write boundary. Inference is for exploration only.

## Compression cheat sheet
- **zstd** — default: best ratio/speed balance
- **snappy** — CPU-starved readers, hottest data
- **gzip** — legacy compatibility only; never for hot analytics
- Dictionary encoding: leave ON for low-cardinality strings (it is most of the win)

## Format migration checklist (CSV/JSON → Parquet)
- [ ] Explicit target schema written down (names, types, nullability, timezone policy)
- [ ] Converter runs at ingestion, not ad hoc on laptops
- [ ] **Parity check**: same aggregation on old and new copies returns identical results
      (`rows`, `count distinct` of a key, `sum` of every additive measure)
- [ ] Row-group size left at engine default unless profiling says otherwise
- [ ] Consumers repointed and confirmed; old copies expire on a dated schedule
- [ ] Small-files check: target files ≥ ~16MB or a compaction step exists

## Parity SQL (copy-paste)
```sql
SELECT 'old' AS side, COUNT(*), COUNT(DISTINCT id), ROUND(SUM(measure),2) FROM read_csv_auto('old.csv')
UNION ALL
SELECT 'new', COUNT(*), COUNT(DISTINCT id), ROUND(SUM(measure),2) FROM read_parquet('new.parquet');
-- migration is done when the two rows are identical
```
