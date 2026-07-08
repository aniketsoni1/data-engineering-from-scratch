# Capstone — Retail Sales Lakehouse

Build a full medallion lakehouse for a multi-store retailer: point-of-sale
extracts land daily, products change price (history matters!), and finance
wants store-level daily marts they can trust.

**Curriculum you'll compound:** phases 05 (idempotency), 06 (medallion),
08 (warehouse loads), `patterns/slowly-changing-dimensions`, `patterns/backfills`.

## Architecture

```mermaid
graph LR
    A[POS daily CSVs<br/>per store] --> B[bronze/sales<br/>ingest partitions + envelopes]
    P[product master feed] --> BP[bronze/products]
    B --> S[silver/sales<br/>deduped · typed · trip-wired]
    BP --> SP[silver/dim_product_scd2<br/>price history versions]
    S --> G1[gold/daily_store_sales]
    S --> G2[gold/product_performance<br/>joined AS-OF sale time]
    SP --> G2
    G1 --> Q[quality gates]
    G2 --> Q
```

## Milestones
1. **Walking skeleton (day 1):** one store, one day → bronze → silver → one gold row.
2. Bronze ingestion for all stores with provenance envelopes + run ledger.
3. Silver: dedup policy (receipt_id, first-wins), validity filters, event-date partitions.
4. `dim_product` as SCD2 — price changes create versions; sales join **as-of sale time**.
5. Gold marts + declarative quality rules (uniqueness, RI, revenue parity to the cent).
6. Backfill driver for late store files; chaos-test a mid-write crash.

## Starter code
`src/scd2_products.py` implements the as-of join core (with tests) — the part
most people get wrong first. Extend it rather than starting cold.

## GitHub Actions notes
- Reuse this repo's `data-pipeline.yml` shape: cron + workflow_dispatch with a
  `store` input; upload `data/gold/**` + quality reports as artifacts.
- Add a `backfill.yml` with `workflow_dispatch` inputs `start_date`/`end_date`
  that calls your backfill driver in dry-run unless `confirm: true`.

## Expected outputs
- `data/gold/daily_store_sales.csv` — one row per store per day; revenue matches
  raw receipts to the cent (parity test committed).
- `data/gold/product_performance.csv` — revenue attributed to the price version
  **valid at sale time** (the SCD2 payoff; test with a price change mid-window).
- `reports/data_quality_report.md` — all critical rules green.
- A rerun of any day changes nothing (idempotency test committed).
