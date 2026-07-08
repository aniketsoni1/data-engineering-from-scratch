# Artifact — Pipeline SLO Starter Pack

## Run-ledger schema (append after EVERY run, success or not)
```json
{"pipeline": "orders_daily", "run_date": "2026-06-22", "status": "success",
 "started": "2026-06-22T04:00:11Z", "finished": "2026-06-22T04:08:02Z", "rows": 50411}
```
No ledger → no SLOs → only adjectives. Start appending today; set SLOs in a month.

## Default SLOs by cadence (starting points, tune with a month of data)
| Cadence | freshness | min_success_rate | duration SLO |
|---|---|---|---|
| hourly | 3h | 0.98 | p95 ≤ 2× median |
| daily (04:00) | 30h | 0.90 | p95 ≤ 2× median |
| weekly | 8d | 0.80 | p95 ≤ 2× median |

Freshness = age of last SUCCESS. Always. Failed runs refresh nothing.

## Rollup rules (write yours down; these are this repo's)
- **breached**: freshness SLO broken OR budget burn > 100%
- **at-risk**: burn ≥ 70% OR any single SLO (rate, duration) missed
- **healthy**: everything else
- Alert on TRANSITIONS, not on individual failed runs.

## Error-budget policy (the social contract)
| Burn | Action |
|---|---|
| < 50% | ship freely |
| 50-70% | mention in standup |
| 70-100% | freeze risky changes to this pipeline; reliability work first |
| > 100% | incident review (template below); page if consumer-facing |

## Blown-budget review template (30 minutes, blameless)
1. Timeline: first failure → detection → mitigation → recovery (timestamps from the ledger)
2. Which SLO(s) broke, by how much, for whom (name the downstream consumers)
3. Detection gap: did a HUMAN notice before the status page? Why?
4. Contributing causes (plural — single root causes are folklore)
5. Actions: 1 prevention, 1 detection improvement, 1 doc/runbook fix — each with an owner
6. SLO recalibration: was the target wrong? (Sometimes the fix is honesty)

## The one-question audit
"Which of your pipelines is closest to blowing its budget right now?"
If the answer takes more than 10 seconds, you don't have SLOs — you have hopes.
