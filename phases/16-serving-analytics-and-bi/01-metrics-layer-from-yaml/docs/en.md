---
title: A Metrics Layer from YAML
phase: 16-serving-analytics-and-bi
lesson: 01-metrics-layer-from-yaml
tags: [metrics-layer, bi, serving, semantic-layer, yaml]
tools: [python, duckdb, yaml]
estimated_time_minutes: 120
difficulty: intermediate
artifact: outputs/artifact.md
---

# A Metrics Layer from YAML

Monday, 9:03. Three dashboards show three different "net revenues". All three queries
are *correct* — they just encode three different beliefs about refunds. The fix is not
better SQL review; it is making the definition exist **once**, as data, with everything
downstream compiled from it. That idea — the metrics/semantic layer — is having its
vendor moment; this lesson builds the working core so you can evaluate the vendors
(or serve a small company without one).

## The real-world problem

`net_revenue` means `SUM(revenue) - SUM(refunds)` to finance. The web team's dashboard
forgot refunds. The exec spreadsheet computes AOV as `AVG(daily_aov)` — averaging
averages, off by whatever the volume mix says that week. Every consumer re-implements
definitions because there is nowhere else to get them. Costs: meetings about whose
number is right, and the slow death of trust in the data platform.

## Concepts

- **Definitions as data.** `metrics.yml` holds name, description, `expr`, allowed
  `dimensions`, optional canonical `filter`. A metric change is a one-line reviewable
  diff — with finance in the reviewers.
- **The compiler** turns `(metric, dimensions)` into SQL. Three validations do the
  governance work: unknown metrics fail with the known list; disallowed dimensions
  fail loudly (asking for `web_revenue` by `channel` is a *category error* — the
  filter already fixed the channel); results are deterministically ordered.
- **Ratio metrics are one expr** — `SUM(revenue)-SUM(refunds)) / SUM(orders)` — so the
  averaging-averages bug becomes structurally impossible rather than procedurally
  discouraged. The test proves total AOV equals net/orders, not the mean of daily AOVs.
- **Serving is boring on purpose**: the same definitions feed a CSV export, a JSON
  summary (for APIs/artifacts), and a dependency-free HTML scorecard. BI tools are
  optional; consistency is not.

## Build it

`code/main.py`: `load_definitions`, `compile_metric` (validation + SQL generation),
`run_metric` (DuckDB execution), `export_all` (CSV + JSON), `render_dashboard`
(static HTML — serving can be a file).

```bash
cd phases/16-serving-analytics-and-bi/01-metrics-layer-from-yaml/code
python main.py --metric net_revenue --by region
```

## Use it

`net_revenue` by region returns eu = 21,252.25 and us = 29,620.25 — hand-verified in
the tests against the CSV, because a metrics layer whose numbers nobody hand-checked
once is just centralized wrongness. Open `_workdir/dashboard.html` for the scorecard;
`data/expected/metrics_summary.csv` pins all five metrics as the lesson's contract.

## Production considerations

- **Real implementations to study**: dbt's semantic layer/MetricFlow, Cube, LookML.
  Same shape: definitions → compiler → many consumers. You now speak their language.
- **Grain and additivity**: this lesson's gold table is already aggregated by
  date×region×channel. Document what each metric may be summed over — ratio metrics
  must always recompute from components, never be re-averaged (the layer enforces it;
  the docs must explain it).
- **Metric versioning**: when finance changes a definition, version it
  (`net_revenue_v2`) through a deprecation window. Silent redefinitions are how you
  get two Mondays of chaos instead of zero.
- **Caching**: compiled queries are deterministic, so (metric, dims, data-version) is
  a perfect cache key — this is exactly what the vendors sell.
- **Testing**: every metric gets one hand-computed test and one contract file. Both
  exist in this lesson; keep the habit.

## The artifact

`outputs/artifact.md` — the **Metric Definition Template + review checklist**: the
YAML fields every metric must fill (including owner and additivity), and the questions
reviewers ask before a metric ships.

## Further reading

- dbt MetricFlow docs; Cube.dev docs (compare with your 150-line compiler)
- "One metric, one owner" — any writeup on metric governance
