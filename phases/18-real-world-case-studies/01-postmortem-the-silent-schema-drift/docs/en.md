---
title: "Postmortem: the Silent Schema Drift"
phase: 18-real-world-case-studies
lesson: 01-postmortem-the-silent-schema-drift
tags: [case-study, schema-drift, incident-response, postmortem, adapters]
tools: [python, duckdb, sql]
estimated_time_minutes: 120
difficulty: intermediate
artifact: outputs/artifact.md
---

# Postmortem: the Silent Schema Drift

This is a case-study lesson: a realistic incident, replayed end-to-end with code. You
get the two weeks of feed data, the three consumer queries, and the 2 a.m. feeling.
The skills come from earlier phases; this lesson is about *sequencing them under
pressure* — and about the incident habits that turn a bad week into a better system.

## The real-world problem — the incident narrative

**Week 24.** The partner's orders feed is boring and beloved: `order_total`,
`currency`, five columns, USD, done.

**Week 25, Monday.** The partner ships a "minor upgrade" (their words, in an email
sent to an inbox nobody reads). `order_total` → `total_amount`. `currency` →
`currency_code`. A new `payment_method` column. And — the detail everyone misses —
currency now arrives as `USD` *and* `usd`, because their new serializer lowercases
some paths.

**Week 25, Friday.** Finance: "revenue is down 100% this week?" The loader never
crashed — it takes whatever columns arrive (bronze discipline without silver's
schema check — half a pattern is worse than none). `weekly_revenue.sql` summed a
column that no longer exists; depending on the engine's mood that's an error nobody
routed, or NULLs nobody summed.

## Concepts — the response sequence

1. **Detect precisely** (`diff_schemas`): added / removed / *likely renames*. The
   rename heuristic (same position, removed↔added pair) is deliberately labeled
   "likely… CONFIRM with producer" — honest tooling distinguishes evidence from
   inference. `payment_method` is correctly *not* claimed as a rename.
2. **Scope before fixing** (`blast_radius`): grep the drifted columns through every
   consumer query. Two of three are hit; `order_counts.sql` is provably fine. Now
   your incident channel has facts: *who* is impacted, exactly.
3. **Fix at one choke point** (`build_adapter`): a view that restores the old
   contract over the new feed — renames mapped back, `UPPER(currency)` absorbing the
   case drift. Three consumers keep their SQL; zero consumer changes. (This is phase
   13's interface thinking applied to schemas.)
4. **Verify with parity** (`verify_recovery`): adapted revenue == raw truth, to the
   cent (917.74 — hand-summed in the tests). An incident is closed by arithmetic,
   not by optimism.

## Build it

```bash
cd phases/18-real-world-case-studies/01-postmortem-the-silent-schema-drift/code
python main.py
```

Then read the tests in order — they *are* the incident timeline: detection, humble
rename heuristics, blast radius, consumers-break-without-adapter (the counterfactual),
adapter recovery, the lowercase-currency catch, parity.

## Use it

Now run the prevention counterfactual in your head: phase 10's `schema` rule
(severity: critical) on this feed would have failed the *Monday* load with
`drift: expected [...order_total...], got [...total_amount...]` — Friday's finance
question never happens. The whole incident costs one blocked run and one adapter PR.
That asymmetry — five days of wrong revenue vs one loud Monday failure — is the
entire argument for phase 10.

## Production considerations

- **Adapters are tourniquets, not treaties.** The view unblocks consumers *today*;
  the real fix is a data contract with the producer (see `patterns/data-contracts`)
  and a deprecation path for the adapter. Adapters that live forever become the
  next incident's archaeology.
- **Write the postmortem while it hurts** — blameless, timestamped, with the
  detection gap stated plainly ("we learned from finance, not from monitoring").
  The artifact template turns this into 30 minutes.
- **Producers announce; consumers verify.** Even with perfect partners, the schema
  check runs anyway. Trust is not a control.
- **Value drift hides behind schema drift**: the `usd`/`USD` split was the second
  bug, found only because the fix included parity checks. Always re-run
  accepted-values checks after any drift event.

## The artifact

`outputs/artifact.md` — the **Data Incident Postmortem Template**, pre-filled with
this very incident as the worked example.

## Further reading

- `patterns/data-contracts` and `patterns/schema-evolution` in this repo
- Google SRE book, "Postmortem Culture: Learning from Failure"
