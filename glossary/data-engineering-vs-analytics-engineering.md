# Data Engineering vs Analytics Engineering

Job titles blur; responsibilities shouldn't. This page draws the working
boundary this curriculum uses — and why the overlap is a feature.

## The one-sentence versions

- **Data engineering** builds and operates the systems that move, store, and
  guarantee data: ingestion, lakes, pipelines, orchestration, reliability.
- **Analytics engineering** turns guaranteed raw data into trusted, documented,
  tested business models: transformations, marts, metrics, semantic layers.

## The handoff point

The cleanest contract: **data engineering delivers reliable, documented raw and
conformed data (bronze + silver); analytics engineering owns modeled truth
(marts, metrics — the gold layer and up).** Quality checks live on BOTH sides
of the line — each side tests what it promises.

| Concern | DE | AE |
|---|---|---|
| API/file ingestion, CDC | ✅ owns | consumes |
| Lake layout, formats, partitioning | ✅ owns | advises |
| Orchestration, retries, SLOs | ✅ owns | consumes |
| Staging models (rename/type) | collaborates | ✅ owns |
| Dimensional models, marts | advises | ✅ owns |
| Metric definitions | consumes | ✅ owns (with finance) |
| Data contracts w/ producers | ✅ owns | co-signs |
| Quality rules | on feeds & silver | on models & metrics |
| BI tool semantics | — | ✅ owns |

## Where this curriculum sits

Phases 00–08 and 10–17 are data engineering's core. Phase 09 (dbt-style
transformations) and phase 16 (metrics layer) deliberately cross into analytics
engineering — because the best engineers on either side can read the other's
work, and because in small teams one person IS both.

## Signals you've drawn the line wrong

- Analysts re-implement dedup logic in notebooks → silver isn't finishing its job.
- Data engineers get paged for metric definition disputes → the metrics layer
  lacks business owners.
- Every AE model starts by fixing types and encodings → bronze/silver contract
  is broken; push cleaning upstream.
- Nobody can say who owns a failing dashboard number → the handoff table above
  was never filled in for your org. Fill it in. Today.
