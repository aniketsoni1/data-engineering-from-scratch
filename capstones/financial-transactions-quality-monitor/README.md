# Capstone — Financial Transactions Quality Monitor

Build the guardian, not the pipeline: a standalone quality service that watches
a stream of transaction batches, combines static rules with statistical anomaly
detection, and publishes trustworthy daily verdicts.

**Curriculum you'll compound:** phase 10 (declarative rules), phase 17 (SLOs &
reports), `patterns/error-handling-and-retries`, `patterns/data-contracts`.

## Architecture

```mermaid
graph LR
    A[daily transaction batches] --> B[contract gate<br/>schema + types + accepted values]
    B -->|pass| C[static rules engine<br/>nulls · unique · RI · amounts]
    B -->|structural breach| X[batch rejected → producer report]
    C --> D[anomaly layer<br/>volume & amount z-scores vs trailing window]
    C -->|row violations| DLQ[quarantine + reasons]
    D --> R[verdict: green / investigate / block]
    R --> P[reports: md + json + trend history]
```

## Milestones
1. **Walking skeleton:** one batch through contract gate → static rules → verdict.
2. Full rulebook: keys, amounts (Decimal!), currencies, RI to accounts.
3. Trailing-window anomaly layer (`src/anomaly.py` is your tested starter):
   volume and amount z-scores, warm-up handling, tunable thresholds.
4. Quarantine with replay tooling; producer-facing violation reports.
5. Verdict history → trend report; alert only on verdict TRANSITIONS.
6. Chaos week: replay 30 days with planted incidents; tune until zero false pages.

## GitHub Actions notes
- `data-quality.yml` shape from this repo: schedule + dispatch, `--strict` gate,
  reports uploaded with `if: always()`.
- Keep a `verdicts.ndjson` artifact across runs (download-modify-upload or commit
  to a data branch) so trends survive runner ephemerality.

## Expected outputs
- `reports/quality_verdict.md` — today's verdict with every rule + anomaly score.
- `reports/verdict_history.csv` — 30-day trend the on-call can read at a glance.
- Quarantine NDJSON with replay-sufficient context per rejected row.
- A planted $1M-day in fixtures flips the verdict to `investigate` (test committed).
