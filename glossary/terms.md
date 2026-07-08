# Glossary — Terms

Working definitions as used throughout this curriculum. Where a term is taught
hands-on, the phase is linked.

**ACID** — Atomicity, Consistency, Isolation, Durability: transaction guarantees.
Analytical lakes traded these away, then spent a decade rebuilding them as table
formats (see *manifest commit*, phase 13).

**Backfill** — Reprocessing a historical date range through a pipeline, oldest
first, with a plan, dry-run, and resume ledger. `patterns/backfills`.

**Batch processing** — Processing data in scheduled, bounded chunks (phase 05).
Contrast *streaming*.

**Bronze / Silver / Gold** — The medallion layers: raw-immutable / clean-conformed /
consumable-aggregated (phase 06).

**CDC (Change Data Capture)** — Reading a database's change log (inserts/updates/
deletes) instead of polling tables; the rigorous fix for what *incremental loads*
approximate.

**Checkpoint** — Persisted progress (page number, offset, watermark) that lets a
crashed job resume instead of restart (phase 04).

**Columnar format** — Storage layout grouping values by column (Parquet, Arrow),
enabling column pruning and aggressive compression (phase 03).

**Conformed dimension** — One dimension shared by multiple fact tables, so metrics
join consistently across domains (phase 02).

**Data contract** — A versioned, machine-enforced agreement between producer and
consumer: columns, types, constraints, owner, SLA. `patterns/data-contracts`.

**Data lake** — Files (usually Parquet) in cheap object storage, organized by
convention rather than by a database engine (phases 06, 13).

**Data lineage** — Which sources feed which outputs, recoverable from
transformation code (phase 15).

**Data mart** — A small, opinionated, consumable table answering one business
question well; the gold layer's unit of delivery (phases 06, 16).

**Dead letter queue (DLQ)** — Quarantine for records that permanently fail
processing, preserved with error context for replay.
`patterns/error-handling-and-retries`.

**Dimension** — A table of *things* (customers, products, dates) described by
attributes; referenced by facts (phase 02).

**Dimensional modeling** — Organizing analytics schemas into facts and dimensions
(star schemas) for understandable, fast querying (phase 02).

**Error budget** — The failure rate you planned to tolerate (1 − SLO); spending it
is normal, blowing it is an incident (phase 17).

**Event time vs processing time** — When something happened vs when your system
learned of it. The gap is where streaming correctness lives (phase 12).

**Fact table** — One row per business event, holding measures and foreign keys to
dimensions; long and thin (phase 02).

**Freshness** — Age of the newest *successfully produced* data. The user-facing
truth of pipeline health (phases 10, 17).

**Golden file** — A reviewed, committed expected-output file that tests compare
against byte-for-byte (phase 14).

**Grain** — The precise meaning of one row in a table ("one row = one order
line"). Every modeling bug is a grain bug in costume (phase 02).

**Hive partitioning** — Encoding partition keys in directory names
(`date=2026-06-01/`), letting engines prune by path (phase 06).

**Idempotency** — Running a job N times has the same effect as once. The
foundational operational property (phase 05, `patterns/idempotent-pipelines`).

**Incremental load** — Extracting only rows changed since a persisted watermark,
with an overlap window for late commits. `patterns/incremental-loads`.

**Late-arriving data** — Facts that land after their event date's aggregates were
published; handled by restatement or side outputs (phase 12,
`patterns/late-arriving-data`).

**Lineage** — See *data lineage*.

**Manifest commit** — Making multi-file writes atomic on object storage by
swapping a single pointer file listing the current snapshot's files (phase 13).
The kernel of Iceberg/Delta/Hudi.

**Medallion architecture** — See *Bronze / Silver / Gold*.

**Metrics layer / semantic layer** — Business metric definitions stored as data,
compiled to SQL, consumed by every tool from one source of truth (phase 16).

**Orchestrator** — The system that runs DAG tasks in dependency order with
retries, skip cascades, state, and resume (phase 11).

**Partition** — A subdivision of a dataset (usually by date) that queries can
skip wholesale (phase 06, `patterns/partitioning-strategies`).

**PII** — Personally Identifiable Information; detected by pattern+name+checksum
scanning, tracked via lineage (phase 15).

**Provenance envelope** — Metadata wrapped around raw records at ingestion:
source, fetch time, page, checksum (phase 04).

**Quarantine / rejects** — Structured storage of rows that failed validation,
with line numbers and reasons — never silently dropped (phase 01).

**Referential integrity** — Every foreign key resolves to a parent row; in
analytics engines, a quality check you run, not a constraint you get (phases 02, 10).

**Reject ratio circuit breaker** — Failing a whole batch when too many rows
reject, signaling a format change rather than dirt (phase 01).

**Run ledger** — Append-only log of every pipeline run: date, action, counts,
fingerprints. Feeds idempotent skips and SLO arithmetic (phases 05, 17).

**Schema drift** — A dataset's structure changing without coordination; detected
by schema checks, survived via adapters (phases 10, 18).

**Schema evolution** — Deliberate, versioned schema change with compatibility
rules. `patterns/schema-evolution`.

**SCD (Slowly Changing Dimension)** — Strategies for dimension attribute change:
Type 1 overwrites (phase 08), Type 2 keeps versioned history
(`patterns/slowly-changing-dimensions`).

**Sessionization** — Grouping events into activity bursts separated by gaps;
the gaps-and-islands window pattern (phase 07).

**SLO (Service Level Objective)** — A measurable reliability target (freshness,
success rate, duration) a pipeline promises its consumers (phase 17).

**Star schema** — Fact table centered among dimension tables (phase 02).

**Surrogate key** — A warehouse-minted meaningless integer identifying a
dimension row; decouples identity from mutable natural keys (phase 02).

**Tumbling window** — Fixed, non-overlapping event-time buckets for streaming
aggregation (phase 12).

**Watermark (incremental)** — The high-water mark of extracted change timestamps.
`patterns/incremental-loads`.

**Watermark (streaming)** — A claim that (almost) all events up to time T have
arrived: max event time minus allowed lateness (phase 12).

**UNKNOWN member** — The permanent `-1` dimension row that catches facts with
unresolvable keys, preserving measures while flagging the gap (phase 08).
