# Roadmap

The curriculum ships **20 flagship lessons — one per phase — every one meeting
the full lesson contract** (runnable code, 5+ tests, sample + expected data,
artifact, quiz). Each phase lists its planned expansion lessons below; ✅ =
shipped, ◻️ = planned and open for contribution (see CONTRIBUTING.md, use
`scripts/create_new_lesson.py`).

Planned lessons are scoped deliberately: pick one, open a `lesson proposal`
issue, and it's yours.

## Phase 00 — Setup & Tooling
- ✅ 01-environment-bootstrap
- ◻️ 02-git-for-data-engineers (data-aware .gitignore, LFS trade-offs, hooks)
- ◻️ 03-make-and-task-runners
- ◻️ 04-docker-for-local-data-stacks

## Phase 01 — Python, SQL & Linux Foundations
- ✅ 01-rock-solid-csv-ingestion
- ◻️ 02-pathlib-and-files-that-do-not-bite
- ◻️ 03-sql-joins-from-zero-to-confident
- ◻️ 04-linux-pipes-for-data-work (cut/sort/uniq/awk as a mini-ETL)
- ◻️ 05-logging-that-debugs-itself

## Phase 02 — Data Modeling & Relational Design
- ✅ 01-star-schema-from-flat-file
- ◻️ 02-normalization-and-when-to-stop
- ◻️ 03-keys-constraints-and-indexes
- ◻️ 04-modeling-events-vs-state

## Phase 03 — File Formats & Storage
- ✅ 01-csv-json-parquet-showdown
- ◻️ 02-arrow-zero-copy-interchange
- ◻️ 03-compression-codecs-benchmarked
- ◻️ 04-row-group-tuning-and-statistics

## Phase 04 — APIs & Data Ingestion
- ✅ 01-resilient-api-ingestion
- ◻️ 02-oauth-and-secrets-hygiene
- ◻️ 03-webhooks-vs-polling
- ◻️ 04-scraping-etiquette-and-caching

## Phase 05 — Batch Pipelines
- ✅ 01-idempotent-batch-pipeline
- ◻️ 02-backfill-driver (promote `patterns/backfills` into a full lesson)
- ◻️ 03-config-driven-pipelines
- ◻️ 04-pipeline-cli-design

## Phase 06 — Data Lake & Medallion Architecture
- ✅ 01-bronze-silver-gold-local-lake
- ◻️ 02-compaction-and-small-files
- ◻️ 03-lake-catalogs-and-discovery
- ◻️ 04-retention-and-gdpr-deletes

## Phase 07 — DuckDB & Analytical SQL
- ✅ 01-window-functions-that-matter
- ◻️ 02-ctes-and-query-shape
- ◻️ 03-explain-plans-for-humans
- ◻️ 04-pivots-unpivots-and-list-aggs

## Phase 08 — Data Warehousing
- ✅ 01-facts-dimensions-and-upserts
- ◻️ 02-scd2-in-the-warehouse (promote the pattern)
- ◻️ 03-semi-additive-facts-and-snapshots
- ◻️ 04-multi-grain-fact-design

## Phase 09 — dbt-style Transformations
- ✅ 01-mini-dbt-model-runner
- ◻️ 02-incremental-models
- ◻️ 03-model-documentation-and-exposure
- ◻️ 04-migrating-the-mini-runner-to-real-dbt

## Phase 10 — Data Quality & Observability
- ✅ 01-declarative-quality-rules
- ◻️ 02-anomaly-detection-on-metrics
- ◻️ 03-quality-dashboards-and-trends
- ◻️ 04-writing-quality-rules-people-respect

## Phase 11 — Orchestration & Scheduling
- ✅ 01-build-a-dag-orchestrator
- ◻️ 02-cron-timezones-and-catchup
- ◻️ 03-sensors-and-event-triggers
- ◻️ 04-porting-the-dag-to-airflow-and-dagster

## Phase 12 — Streaming Data Engineering
- ✅ 01-micro-batch-windows-and-watermarks
- ◻️ 02-kafka-redpanda-hands-on (uses docker/docker-compose.streaming.yml)
- ◻️ 03-exactly-once-the-honest-version
- ◻️ 04-session-windows-in-streams

## Phase 13 — Cloud Data Engineering Patterns
- ✅ 01-storage-abstraction-and-manifest-commits
- ◻️ 02-minio-a-real-s3-on-your-laptop
- ◻️ 03-iceberg-delta-what-the-formats-add
- ◻️ 04-cost-models-of-cloud-analytics

## Phase 14 — CI/CD for Data Pipelines
- ✅ 01-the-data-test-pyramid
- ◻️ 02-environments-dev-staging-prod-for-data
- ◻️ 03-blue-green-table-deployments
- ◻️ 04-pre-merge-data-diffing

## Phase 15 — Security, Governance & Lineage
- ✅ 01-pii-scanning-and-sql-lineage
- ◻️ 02-column-level-lineage-with-sqlglot
- ◻️ 03-access-models-and-row-level-security
- ◻️ 04-audit-logs-that-answer-auditors

## Phase 16 — Serving Analytics & BI
- ✅ 01-metrics-layer-from-yaml
- ◻️ 02-caching-and-freshness-tradeoffs
- ◻️ 03-apis-over-gold-tables
- ◻️ 04-dashboard-design-for-trust

## Phase 17 — Production Readiness
- ✅ 01-pipeline-slos-and-error-budgets
- ◻️ 02-runbooks-and-oncall-for-data
- ◻️ 03-capacity-and-cost-forecasting
- ◻️ 04-disaster-recovery-drills

## Phase 18 — Real-World Case Studies
- ✅ 01-postmortem-the-silent-schema-drift
- ◻️ 02-the-backfill-that-ddosed-the-source
- ◻️ 03-the-metric-that-meant-four-things
- ◻️ 04-migrating-a-warehouse-without-stopping-it

## Phase 19 — Capstone Projects
- ✅ 01-capstone-launchpad (+ 5 shipped capstone scaffolds in `capstones/`)
- ◻️ 02-capstone-showcase-gallery (community submissions)

## Infrastructure roadmap
- ◻️ `outputs/index.json` → static catalog site (GitHub Pages)
- ◻️ Column-level lineage across the sample pipeline
- ◻️ Devcontainer + Codespaces config
- ◻️ Translations of lesson docs (`docs/<lang>.md` slots exist by design)
