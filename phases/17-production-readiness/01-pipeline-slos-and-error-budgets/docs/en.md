---
title: Pipeline SLOs & Error Budgets
phase: 17-production-readiness
lesson: 01-pipeline-slos-and-error-budgets
tags: [slo, error-budget, reliability, freshness, observability]
tools: [python, yaml]
estimated_time_minutes: 120
difficulty: advanced
artifact: outputs/artifact.md
---

# Pipeline SLOs & Error Budgets

"Is the data pipeline reliable?" — asked in every quarterly review, answered with
adjectives. This lesson replaces the adjectives with arithmetic. SRE gave services
SLOs and error budgets twenty years ago; data pipelines deserve the same, with one
twist that changes everything: **for data, freshness is the user-facing truth**.
A pipeline can be 100% green and its data can still be nine days dead.

## The real-world problem

Three pipelines, three different lies the naive dashboards tell. `orders_daily` "looks
fine" — but one run in eight failed and one took 21 minutes against a 15-minute
expectation; how close is it to trouble? `weather_hourly` failed twice last night —
is that panic-worthy? And `stale_feed` is the killer: every run green, and the last
one was June 18th. Nobody scheduled it after the migration. Status page: 🟢. Data:
archaeology. You need metrics that catch all three, and a rollup a VP can read.

## Concepts

- **Freshness anchors on the last SUCCESS.** Failed runs don't refresh data, so
  freshness = `as_of − max(finished of successful runs)`. This is the metric that
  catches `stale_feed` (and its cousin: the job that silently stopped being
  scheduled). The test suite pins this exact subtlety.
- **Success rate over a window** — with a floor set per pipeline (`min_success_rate`),
  because a 2%-failure daily job and a 2%-failure hourly job are different worlds.
- **p95 duration, never the mean.** Six 8-minute runs and one 21-minute run average
  to ~10 (fine!) while the p95 says 21 (not fine). Tails are where SLAs die.
- **Error budget** = `1 − min_success_rate`: the failure you *planned* to tolerate.
  Burn = failures used / budget. The reframe matters socially: at 83% burn you don't
  argue about whether one failure "counts" — you see a budget nearly spent and slow
  down risky changes. Burn > 100% = breached, full stop.
- **Rollup tiers** (healthy / at-risk / breached) with *written* rules — the tests
  encode them, so the rules can't drift into vibes.

## Build it

`code/main.py`: `load_runs` (the NDJSON ledger — the same shape every lesson since
phase 05 has been appending), `percentile` (nearest-rank: simple, deterministic,
defensible in a postmortem), `evaluate_pipeline` (the four metrics + rollup),
`render_status_page`.

```bash
cd phases/17-production-readiness/01-pipeline-slos-and-error-budgets/code
python main.py
```

## Use it

The status page reads exactly as designed: `orders_daily` 🟡 at-risk (83.3% budget
burn *and* a p95 blowout hiding behind an 88% success rate), `weather_hourly` 🔴
breached (fresh failures broke freshness; burn 666%), `stale_feed` 🔴 breached
despite a **100% success rate** — green runs, dead data. That third row is the
lesson. Exit code follows the worst status, so this same script *is* a CI gate.

## Production considerations

- **The ledger is the prerequisite.** Every pipeline appends {pipeline, run_date,
  status, started, finished, rows} — phase 05's manifest discipline pays out here.
  No ledger, no arithmetic, only adjectives.
- **Set SLOs from consumer needs, not pipeline pride.** "Dashboard must be fresh by
  09:00" → freshness SLO 30h on a daily 04:00 job. Unconsumed pipelines don't need
  SLOs; they need deletion.
- **Budget burn drives behavior**: >70% burn = freeze risky changes on that pipeline;
  blown = incident review, not blame. The number depersonalizes the conversation —
  that's its real job.
- **Alert on state *transitions*** (healthy→at-risk, anything→breached), not on
  every failed run. A retried-and-recovered 04:00 failure that met freshness by
  06:20 (see orders_daily on the 22nd) is a log line, not a page.
- **Publish the page.** A status page stakeholders can read replaces twenty "is the
  data fresh?" Slacks a week. Commit it, schedule it, link it in every alert.

## The artifact

`outputs/artifact.md` — the **SLO Starter Pack**: default SLO values by pipeline
cadence, the run-ledger schema, the rollup rules, and the incident-review template
for a blown budget.

## Further reading

- Google SRE Workbook, "Implementing SLOs" — swap 'requests' for 'runs'
- This repo's `scripts/generate_data_quality_report.py` — quality and reliability
  reports are siblings; serve them together
