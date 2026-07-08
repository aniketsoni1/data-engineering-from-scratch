# Capstone — Weather & Mobility Correlator

Take this repo's flagship pipeline (`pipelines/urban-mobility-weather`) from
3 fixture days to a real multi-city, multi-month analytical product with
statistically honest conclusions.

**Curriculum you'll compound:** phases 04 (resilient APIs), 06 (medallion),
07 (analytical SQL), 16 (metrics), `patterns/incremental-loads`.

## Architecture

```mermaid
graph LR
    O[Open-Meteo archive API<br/>N cities, keyless] --> B[bronze/weather<br/>city partitions]
    T[bike-share public data<br/>monthly CSV/ZIP drops] --> B2[bronze/trips]
    B --> S[silver: hourly weather<br/>conformed across cities]
    B2 --> S2[silver: trips<br/>deduped · validated]
    S --> G[gold/daily_city_weather_mobility]
    S2 --> G
    G --> AN[analysis layer<br/>elasticity: trips ~ temp, rain buckets]
    AN --> M[metrics.yml → exports + scorecard]
```

## Milestones
1. **Walking skeleton:** reuse the repo pipeline; add a second city end-to-end.
2. Incremental monthly ingestion with watermarks (no full reloads).
3. Conform trips schemas across systems (each city's export differs — schema
   evolution in the wild); document every mapping.
4. `src/rain_elasticity.py` (tested starter): bucket days by precipitation,
   quantify ridership deltas with honest minimum-sample handling.
5. Metrics layer for the headline numbers; static scorecard per city.
6. Writeup: where correlation is strong, where confounded (weekends! seasons!)
   — the honesty is the portfolio piece.

## GitHub Actions notes
- Monthly cron (`0 6 3 * *`) with `--live`; fixtures keep PRs deterministic.
- Matrix over cities: `strategy: matrix: city: [berlin, london, vienna]`.

## Expected outputs
- `data/gold/daily_city_weather_mobility/*.parquet` — one row per city-day.
- `reports/elasticity_by_city.md` — rain/temperature effects with sample sizes
  and the confounds section (a conclusion without caveats fails review).
- Metrics scorecard HTML per city; all quality gates green across cities.
