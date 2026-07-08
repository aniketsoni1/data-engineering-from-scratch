# Artifact — Capstone Rubric & Reviewer Sheet

## Scoring: 0-4 per dimension, weighted → verdict
≥80% ship it · ≥60% polish · <60% rework

| Dimension (weight) | 0 absent | 2 basic | 4 production-minded |
|---|---|---|---|
| **Data quality (25)** | no checks | a few not-null asserts | declarative rules w/ severities, report artifact, CI gate |
| **Testing (25)** | none | happy-path unit tests | pyramid: unit + component + data tests w/ golden files, all in CI |
| **Idempotency (20)** | rerun = duplicates | some overwrite logic | atomic writes, partition overwrite, run ledger; rerun test exists |
| **Docs (15)** | bare README | setup steps | architecture (Mermaid), decisions + trade-offs, expected outputs, runbook |
| **Ops (15)** | manual runs only | a CI workflow | schedule/dispatch workflows, SLO thinking, status/quality reports published |

## Pre-flight checklist (before writing feature code)
- [ ] One-paragraph scope: what question does the gold layer answer?
- [ ] Walking skeleton in day one: source → bronze → silver → gold → one number
- [ ] Data source picked with license checked; offline fixture committed
- [ ] Repo scaffold passes: `python phases/19-capstone-projects/01-capstone-launchpad/code/main.py`
- [ ] CI green on the skeleton BEFORE feature work begins

## Reviewer questions (answer these in the README preemptively)
1. What happens when I run it twice? (show the test)
2. What happens when the source sends garbage? (show the rule + report)
3. Which number would you bet a paycheck on, and why? (show the parity check)
4. What did you deliberately NOT build? (scope as a decision, not an accident)
5. What broke while building this? (the postmortem habit)

## Self-assessment template
```yaml
assessment:
  data_quality_checks: 0-4
  testing: 0-4
  idempotency: 0-4
  documentation: 0-4
  operations: 0-4
```
Score honestly; the weakest dimension is your next work item, not a footnote.
