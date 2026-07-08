---
title: Window Functions That Matter
phase: 07-duckdb-and-analytical-sql
lesson: 01-window-functions-that-matter
tags: [sql, window-functions, duckdb, sessionization, deduplication]
tools: [duckdb, sql]
estimated_time_minutes: 120
difficulty: intermediate
artifact: outputs/artifact.md
---

# Window Functions That Matter

`GROUP BY` collapses rows; window functions let every row *see its neighbors* while
remaining itself. That one idea powers most of the analytical SQL a data engineer ships:
deduplication, running totals, moving averages, top-N-per-group, sessionization. This
lesson drills exactly those five — the ones you will write this quarter.

## The real-world problem

A rideshare feed lands with a duplicated ride (`r020` twice — an at-least-once delivery,
of course). Product wants cumulative revenue and a 3-day smoothing on the trend chart.
Growth wants each rider's longest rides. Analytics wants *sessions*: rides less than an
hour apart count as one outing. Without window functions this becomes a swamp of
self-joins and correlated subqueries — slow to run and slower to review. With them, each
requirement is one readable OVER clause.

## Concepts

- **Anatomy**: `fn() OVER (PARTITION BY … ORDER BY … <frame>)` — the partition is *who
  you compare with*, the order is *how the lane is sorted*, the frame is *how far you
  look*.
- **The frame clause is where correctness hides.** `ROWS BETWEEN 2 PRECEDING AND CURRENT
  ROW` is a 3-row trailing window; the default frame (`RANGE … CURRENT ROW`) silently
  includes ties — the classic source of "my moving average looks wrong".
- **QUALIFY** (DuckDB, Snowflake, BigQuery) filters on a window result without a
  subquery — `QUALIFY ROW_NUMBER() OVER (…) = 1` is industrial dedup in one line.
- **Gaps and islands**: sessionization = `LAG` to measure the gap to the previous event,
  a boolean "new session?" flag, then a *cumulative sum of the flag* to number the
  islands. Two windows stacked; no joins. This pattern generalizes to outage detection,
  streak counting, and shift reconstruction.
- **Determinism discipline**: every ORDER BY in this lesson ends with a tiebreaker
  column. Un-tiebroken windows are flaky tests waiting to happen.

## Build it

`code/main.py` holds five SQL constants — read them in order; each runner is two lines
of Python. All five compose on top of `SQL_DEDUP`, mirroring production layering: dedup
once in silver, build everything else on the deduped view (phase 06's lesson).

```bash
cd phases/07-duckdb-and-analytical-sql/01-window-functions-that-matter/code
python main.py --pattern sessions
```

## Use it

Trace `u1` through sessionization: rides at 07:58 and 08:40 (42-minute gap → same
outing, session 1), then 18:05 (hours later → session 2). The test suite pins this
exact behaviour, plus the two frame-clause facts people get wrong: day 3's moving
average uses days 1-3, and day 4's drops day 1. The running-total output is a committed
contract file — `cumulative_revenue` must end exactly at the grand total.

## Production considerations

- **Dedup keys and tiebreakers are business decisions.** "PARTITION BY ride_id ORDER BY
  started_at" implies *first* write wins; `fetched_at DESC` implies *latest* wins
  (lesson 06 chose that). Write the choice down next to the SQL.
- **Windows are memory-hungry at scale**: the engine sorts each partition. Skewed
  partitions (one rider with 10M rides) become the slowest node's problem. Pre-filter,
  or bound the window.
- **Moving averages on sparse dates**: `ROWS 2 PRECEDING` means "last 3 *rows*", not
  "last 3 *days*" — if dates have holes, decide whether to densify with a calendar
  spine (dim_date! lesson 02) or accept row semantics. Say which in the model docs.
- **QUALIFY portability**: Postgres lacks it; keep the subquery form in your pocket
  (`SELECT * FROM (SELECT …, ROW_NUMBER() … AS rn) WHERE rn = 1`).

## The artifact

`outputs/artifact.md` — the **Window Function Pattern Library**: all five patterns as
copy-paste SQL with the traps annotated inline.

## Further reading

- DuckDB window functions — https://duckdb.org/docs/sql/window_functions
- "Gaps and Islands" — any Itzik Ben-Gan writing on the subject is gold
