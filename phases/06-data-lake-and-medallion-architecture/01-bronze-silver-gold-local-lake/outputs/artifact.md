# Artifact — Lake Layout Standard (adopt-as-is)

## Directory convention
```
lake/
├── bronze/<source_system>/<dataset>/ingest_date=YYYY-MM-DD/part-NNN.ndjson
├── silver/<domain>/<entity>/<event_date_col>=YYYY-MM-DD/*.parquet
└── gold/<mart_name>.{parquet|csv}          # named for the question it answers
```

## Layer contracts
| | Bronze | Silver | Gold |
|---|---|---|---|
| Content | raw records + provenance envelope | typed, deduped, conformed | aggregated answers |
| Format | as-received (NDJSON/CSV/…) | Parquet | Parquet/CSV |
| Partitioned by | **ingest** date | **event** date | usually none |
| Mutability | append-only, never edited | rebuild-at-will from bronze | rebuild-at-will from silver |
| Schema | whatever arrived | enforced, documented | enforced, documented |
| Consumers | silver builders, auditors | marts, data scientists | dashboards, apps, execs |
| Quality checks | volume, freshness | schema, nulls, uniqueness, RI | business rules, thresholds |

## Ten rules
1. Bronze is append-only. An "edit" to bronze is an incident.
2. Nothing reads bronze except silver builders and auditors.
3. Silver is rebuildable from bronze by one command. Test this quarterly.
4. Silver partitions on event time; bronze on ingest time. Never confuse them.
5. Dedup happens exactly once, in silver, with a written rule (e.g. latest-fetch-wins).
6. Null/reject policy is written next to the silver SQL that implements it.
7. Gold tables are named for questions (`daily_sensor_climate`), not processes (`final_v2`).
8. Every gold table has an owner and at least one quality rule.
9. Partition size target ≥ 16 MB; if smaller, coarsen the key or add compaction.
10. Paths are lowercase, `key=value` hive style, no spaces, no timestamps-as-filenames.

## "Which layer?" decision table
| You want to… | Layer |
|---|---|
| Keep evidence of exactly what arrived | bronze |
| Fix types, drop duplicates, apply corrections | silver |
| Join entities into a reusable clean model | silver |
| Aggregate for a dashboard | gold |
| Apply a business definition ("active user") | gold (documented) |
| Patch one bad value by hand | never — fix silver logic and rebuild |
