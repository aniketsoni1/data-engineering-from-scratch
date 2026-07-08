# Urban Mobility × Weather — the repo's flagship pipeline

A complete, runnable medallion pipeline correlating bike-share ridership with
weather. Offline-first (committed fixtures), optionally live (Open-Meteo, free, no
API key), quality-gated, and orchestrated by GitHub Actions.

## Architecture

```mermaid
graph LR
    A[bike_trips.csv<br/>fixture / partner drop] --> B[bronze/trips<br/>ingest_date partitions + provenance]
    W[Open-Meteo API<br/>or committed fixture] --> C[bronze/weather<br/>ingest_date partitions + provenance]
    B --> D[silver/trips<br/>parquet · deduped · validated · trip_date partitions]
    C --> E[silver/weather<br/>parquet · unnested hourly · weather_date partitions]
    D --> F[gold/daily_mobility_weather.csv]
    E --> F
    D --> G[gold/station_performance.csv]
    F --> H[reports/pipeline_metrics.md<br/>trips↔weather correlations]
    D --> Q[quality engine<br/>13 declarative rules]
    E --> Q
    F --> Q
    Q --> R2[reports/data_quality_report.md + .json]
```

## Run it

```bash
# from the repo root, venv active:
python scripts/run_sample_pipeline.py                 # offline, deterministic
python scripts/run_sample_pipeline.py --live          # real Open-Meteo weather
python scripts/generate_data_quality_report.py --strict
pytest pipelines/ -q                                  # 22 tests
```

Expected offline output: 117 raw trip rows → 114 silver (2 planted duplicates +
1 negative-duration row dropped), 72 weather hours, 3 gold days,
corr(trips, temperature) ≈ +0.99, corr(trips, precipitation) ≈ −0.97 —
the rainy fixture day visibly dents ridership. Quality: 12/13 rules pass; the
one **warn** is the planted `staff` member_type, kept on purpose so reports
always show a real finding.

## Layout

```
config/    pipeline_config.yml (paths, weather window) · quality_rules.yml (13 rules)
src/       bronze_ingest · silver_transform · gold_marts · quality_checks · utils
tests/     22 tests incl. idempotent reruns, bronze immutability, sabotage drills
data/      raw_fixtures (committed) · bronze/silver/gold (rebuilt, gitignored)
reports/   pipeline_metrics.md · data_quality_report.{md,json} (committed samples)
```

## Orchestration

`.github/workflows/data-pipeline.yml` runs this end-to-end on a weekly cron and on
manual dispatch (with a `live` toggle), then uploads the lake + reports as build
artifacts. `.github/workflows/data-quality.yml` rebuilds daily and fails the build
if any **critical** rule breaks.

## Design decisions worth stealing

- **Fixtures are the tested path; live is a flag.** CI never depends on someone
  else's uptime (phase 04's rule).
- **Cleaning policy is written down twice** — as silver SQL and as quality rules —
  so a policy change shows up as a reviewable diff in both places.
- **Provenance envelopes** (`_meta.json` with source + sha256) land beside every
  bronze drop: "where did this come from?" is answerable from the filesystem.
- **The engine reports check *errors* as failures** — the quality report is most
  needed exactly when the data is most broken.
