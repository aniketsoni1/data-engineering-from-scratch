<p align="center">
  <img src="assets/banner.svg" alt="Data Engineering from Scratch — bronze, silver, gold" width="100%">
</p>

<p align="center">
  <a href="https://github.com/aniketsoni1/data-engineering-from-scratch/actions/workflows/ci.yml"><img src="https://github.com/aniketsoni1/data-engineering-from-scratch/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/aniketsoni1/data-engineering-from-scratch/actions/workflows/data-pipeline.yml"><img src="https://github.com/aniketsoni1/data-engineering-from-scratch/actions/workflows/data-pipeline.yml/badge.svg" alt="data pipeline"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-1a1a1a?style=flat-square" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square" alt="Python 3.11+">
  <a href="#the-curriculum"><img src="https://img.shields.io/badge/phases-20-fca311?style=flat-square" alt="20 phases"></a>
  <a href="#the-curriculum"><img src="https://img.shields.io/badge/lessons-20-fca311?style=flat-square" alt="20 lessons"></a>
  <a href=".github/workflows"><img src="https://img.shields.io/badge/workflows-6-2ea44f?style=flat-square" alt="6 workflows"></a>
</p>

> **Data engineering is the discipline of making data *trustworthy at scale*.**
> This repo teaches it the only way that sticks: you build the ingester, the lake,
> the warehouse loads, the quality engine, the orchestrator, and the SLO monitor —
> from scratch, tested, on your laptop, with the exact habits production demands.
>
> 20 phases · 20 flagship lessons (every one: runnable code + 5-9 tests + real
> datasets + a reusable artifact + a quiz) · 10 reusable patterns · 5 guided
> capstones · a complete sample pipeline orchestrated by GitHub Actions.
> Free, offline-first, MIT.

## Why this repo

Most data engineering material is either tool tutorials (click here in Airflow)
or architecture astronomy (lakehouse whitepapers). The gap in between is where
the job actually lives: *why* pipelines must be idempotent, *what* a watermark
buys you, *how* a schema rename silently zeroes a revenue dashboard — and the
200 lines of code that fix each one forever.

Every lesson here starts with a production failure that costs real teams real
weekends, then builds the fix by hand. By the end, dbt, Airflow, Iceberg, and
Great Expectations stop being magic products and become *ergonomic layers over
mechanisms you've personally implemented*.

## Who this is for

- **Engineers moving into data** — you can code; you need the failure modes and
  the vocabulary.
- **Analysts leveling up** — you know SQL; phases 00-08 make you dangerous,
  09-17 make you production-grade.
- **Self-taught data engineers** — you run pipelines; this fills the "why"
  under your "how" and gives you the tests you wish you had.
- **Educators & teams** — a curriculum with machine-enforced quality: every
  lesson audited by CI, every claim backed by a passing test.

## The curriculum

Flagship lesson shipped per phase; each phase's expansion plan lives in
[ROADMAP.md](ROADMAP.md).

| Phase | Flagship lesson | You build |
|---|---|---|
| [00 Setup & Tooling](phases/00-setup-and-tooling) | Environment Bootstrap | an environment doctor with a DuckDB smoke ETL |
| [01 Python, SQL & Linux](phases/01-python-sql-and-linux-foundations) | Rock-Solid CSV Ingestion | encoding/dialect-proof ingester with a reject quarantine |
| [02 Data Modeling](phases/02-data-modeling-and-relational-design) | Star Schema from a Flat File | dims + facts + surrogate keys, verified lossless |
| [03 File Formats & Storage](phases/03-file-formats-and-storage) | CSV vs JSON vs Parquet | the format showdown with cross-format parity proofs |
| [04 APIs & Ingestion](phases/04-apis-and-data-ingestion) | Resilient API Ingestion | retries, backoff, checkpoints, provenance envelopes |
| [05 Batch Pipelines](phases/05-batch-pipelines) | The Idempotent Batch Pipeline | atomic writes + run ledger + free reruns |
| [06 Lake & Medallion](phases/06-data-lake-and-medallion-architecture) | Bronze, Silver, Gold | a full medallion lake with immutability proofs |
| [07 DuckDB & Analytical SQL](phases/07-duckdb-and-analytical-sql) | Window Functions that Matter | dedup, running totals, top-N, sessionization |
| [08 Data Warehousing](phases/08-data-warehousing) | Facts, Dimensions & Upserts | SCD1 upserts, UNKNOWN members, rerun-safe fact loads |
| [09 dbt-style Transformations](phases/09-dbt-style-transformations) | A Mini dbt | ref() resolution, DAG toposort, declarative tests |
| [10 Data Quality](phases/10-data-quality-and-observability) | Declarative Quality Rules | an 8-check rules engine with dual reports |
| [11 Orchestration](phases/11-orchestration-and-scheduling) | Build a DAG Orchestrator | retries, skip cascades, state, crash-resume |
| [12 Streaming](phases/12-streaming-data-engineering) | Windows & Watermarks | tumbling windows, late-data side outputs |
| [13 Cloud Patterns](phases/13-cloud-data-engineering-patterns) | Manifest Commits | the atomic-pointer trick inside Iceberg/Delta |
| [14 CI/CD for Data](phases/14-cicd-for-data-pipelines) | The Data Test Pyramid | invariants, golden files, CI as the top layer |
| [15 Security & Lineage](phases/15-security-governance-and-lineage) | PII Scanning & SQL Lineage | Luhn-validated scanning + taint-propagation graphs |
| [16 Serving & BI](phases/16-serving-analytics-and-bi) | A Metrics Layer from YAML | one definition, compiled everywhere |
| [17 Production Readiness](phases/17-production-readiness) | SLOs & Error Budgets | freshness, p95, budget burn, a real status page |
| [18 Case Studies](phases/18-real-world-case-studies) | The Silent Schema Drift | a full incident: detect → radius → adapt → verify |
| [19 Capstones](phases/19-capstone-projects) | Capstone Launchpad | a validator + rubric for the 5 capstones below |

**Also inside:** [10 reusable patterns](patterns/) (incremental loads, SCD2,
dedup, schema evolution, late data, partitioning, idempotency, contracts,
backfills, retries — each with tests and production notes) · a
[glossary](glossary/) (terms, myths, DE-vs-AE) · [5 guided capstones](capstones/)
(Retail Lakehouse, Transactions Quality Monitor, Weather×Mobility Correlator,
Customer 360, GitHub Activity Analytics).

## How the phases fit together

```mermaid
graph TD
    P00[00 setup] --> P01[01 python·sql·linux]
    P01 --> P02[02 modeling] & P03[03 formats] & P04[04 apis]
    P02 --> P08[08 warehousing]
    P03 --> P06[06 medallion lake]
    P04 --> P05[05 batch pipelines]
    P05 --> P06
    P06 --> P07[07 analytical sql]
    P07 --> P08
    P08 --> P09[09 dbt-style]
    P09 --> P10[10 data quality]
    P05 --> P11[11 orchestration]
    P10 --> P11
    P11 --> P12[12 streaming]
    P06 --> P13[13 cloud patterns]
    P10 --> P14[14 ci/cd]
    P13 --> P15[15 security·lineage]
    P09 --> P16[16 serving·bi]
    P14 --> P17[17 production readiness]
    P15 --> P17
    P16 --> P17
    P12 --> P18[18 case studies]
    P17 --> P18
    P18 --> P19[19 capstones]
```

## How a lesson works

Every lesson is the same contract (machine-audited by
[`scripts/audit_lessons.py`](scripts/audit_lessons.py) in CI):

```
docs/en.md            the story: real-world problem → build it → use it → production notes
code/main.py          runnable, typed, documented implementation
code/tests/           5-9 behavioural tests incl. failure drills
data/sample/          small adversarial inputs (every weird row is deliberate)
data/expected/        committed output contracts (golden files)
outputs/artifact.md   a checklist/template/SQL pattern you keep forever
quiz.json             6 questions that test understanding, not memory
```

Read the doc, run the code, break it, read the tests, keep the artifact.

## Run it locally

```bash
git clone https://github.com/aniketsoni1/data-engineering-from-scratch.git
cd data-engineering-from-scratch
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

pytest                             # the whole curriculum proves itself (~200 tests)
python scripts/run_sample_pipeline.py     # bronze → silver → gold + quality report
python phases/00-setup-and-tooling/01-environment-bootstrap/code/main.py  # first lesson
```

Or with make: `make setup`, `make test`, `make pipeline`, `make all`.

## The sample pipeline

[`pipelines/urban-mobility-weather/`](pipelines/urban-mobility-weather/) is a
complete production-shaped pipeline: bike-share trips × Open-Meteo weather →
partitioned Parquet medallion lake → gold marts → correlation report → 13
declarative quality rules → Markdown+JSON reports. Offline by default
(committed fixtures make every run deterministic), `--live` for real weather
(free API, no key). Its own 22 tests include idempotent-rerun, bronze-immutability,
and sabotage drills. Expected punchline: `corr(trips, rain) ≈ −0.97` — the rainy
fixture day visibly dents ridership.

## GitHub Actions (the repo runs itself)

| Workflow | Trigger | What it proves |
|---|---|---|
| [`ci.yml`](.github/workflows/ci.yml) | push, PR | ruff + pytest (3.11 & 3.12) + lesson audit + quiz schemas |
| [`data-pipeline.yml`](.github/workflows/data-pipeline.yml) | cron, manual (`live` toggle) | the sample pipeline end-to-end; uploads the lake + reports |
| [`curriculum-audit.yml`](.github/workflows/curriculum-audit.yml) | curriculum paths | lesson contract, catalog freshness, README counts |
| [`data-quality.yml`](.github/workflows/data-quality.yml) | daily cron, pipeline paths | rebuilds the lake, runs all rules `--strict`, publishes reports |
| [`docs-build.yml`](.github/workflows/docs-build.yml) | main pushes | regenerates [`outputs/index.json`](outputs/index.json) (the machine-readable catalog) |
| [`security.yml`](.github/workflows/security.yml) | push, PR, weekly | pip-audit, secret grep, dependency review |

All workflows run in a fresh fork with zero secrets. Least-privilege
permissions throughout — the workflows are curriculum too.

## Contributing

Pick an unclaimed lesson from [ROADMAP.md](ROADMAP.md), open a `lesson proposal`
issue, scaffold with `python scripts/create_new_lesson.py`, and follow the
contract in [AGENTS.md](AGENTS.md) (the repo's operating manual — for humans
and AI agents alike). Full guide: [CONTRIBUTING.md](CONTRIBUTING.md).

## Roadmap (short version)

20/20 phases have their flagship lesson. Next: expansion lessons per phase
(~70 scoped and listed), a static catalog site from `outputs/index.json`,
column-level lineage, devcontainers. Details: [ROADMAP.md](ROADMAP.md).

## License

[MIT](LICENSE) — learn from it, fork it, teach with it, build your team's
onboarding on it. Attribution appreciated, never required.
