# Artifact — Data Incident Postmortem Template

*(Worked example filled from this lesson's incident. Blameless: name systems and
gaps, never people.)*

## 1. Summary (three sentences max)
Partner feed renamed two money-critical columns and began mixed-case currencies in a
"minor upgrade". No schema check existed on the feed; consumers failed silently and
loudly in different ways. Finance detected the issue five days later via a dashboard.

## 2. Impact
- Wrong/missing weekly revenue for week 25 (5 days), LTV model input frozen
- Consumers impacted: weekly_revenue.sql, customer_ltv.sql (order_counts unaffected —
  blast-radius analysis attached)
- Trust impact: finance re-verified 3 prior weeks by hand

## 3. Timeline (timestamps or it didn't happen)
| When | What |
|---|---|
| Mon 09:00 | Partner deploys feed change (announcement email unread) |
| Mon 04:00+ | Loads continue green — loader accepts any columns |
| Fri 10:12 | Finance asks "revenue down 100%?" ← **detection, human** |
| Fri 10:40 | diff_schemas pinpoints 2 removed, 3 added, 2 likely renames |
| Fri 11:05 | Blast radius: 2 of 3 consumers impacted |
| Fri 12:30 | Adapter view deployed; consumers green; parity 917.74 == 917.74 |
| Mon+7 | Producer confirms renames; contract + deprecation plan agreed |

## 4. Detection gap (say it plainly)
We learned from a stakeholder, not from monitoring. A schema rule (phase 10, severity
critical) would have failed Monday's load before any consumer ran.

## 5. Contributing causes (plural, always)
- No schema check on an external feed (control gap)
- Producer change process: announcement-only, to an unread inbox (process gap)
- Consumers query the raw feed directly — no contract choke point (architecture gap)
- Currency case never validated (accepted_values gap — found during fix)

## 6. Actions (one owner each, due-dated)
- [ ] prevention: schema + accepted_values rules on ALL external feeds (owner: platform)
- [ ] detection: drift report auto-posted to #data-incidents on any diff (owner: platform)
- [ ] architecture: consumers move to the contract view; raw table access revoked (owner: analytics)
- [ ] process: partner contract w/ versioned schema + 30-day deprecation (owner: partnerships)
- [ ] adapter retirement date set — tourniquets don't live forever (owner: analytics)

## 7. What went well (keep doing this)
Blast-radius analysis before fixing; adapter at one choke point (zero consumer PRs);
closure by parity arithmetic, not vibes.
