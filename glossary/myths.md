# Glossary — Myths

Beliefs that cost real teams real weekends. Each myth links to the lesson that
dismantles it hands-on.

**"It worked on my machine, so it works."**
Environments drift. Provable environments (doctor scripts, pinned CI) are the
fix, not optimism. → phase 00.

**"CSV is a simple format."**
Encodings, delimiters, quoting, blank lines, locale numerics, header drift.
CSV is an ecosystem of dialects wearing one file extension. → phase 01.

**"We'll just use the natural key."**
Emails change, SKUs get reused, PII leaks into every join. Surrogate keys exist
because identity and attributes must be decoupled. → phase 02.

**"Parquet is always smaller and faster."**
For tiny files, metadata overhead can make Parquet LARGER than CSV, and
millions of small Parquet files are slower than fewer big ones. Columnar wins
at scale, not by magic. → phase 03.

**"The API is reliable; we don't need retries."**
99.9% per-call reliability across 2,000 nightly calls fails every fourth
night. Reliability compounds against you. → phase 04.

**"We can rerun it if it fails."**
Only if it's idempotent. Rerunning an appending job is how revenue doubles in
dashboards. → phase 05.

**"We'll clean the data where it lands, in place."**
Then a cleaning bug destroys the only copy of the truth. Immutable bronze is
the recovery story. → phase 06.

**"DISTINCT removes duplicates."**
It keeps an *arbitrary* survivor. Which duplicate wins is a business decision
encoded in a window's ORDER BY. → phase 07, patterns/deduplication.

**"Averages of averages are fine."**
A 10-order day and a 1000-order day are not equal witnesses. Ratio metrics
recompute from components at every grain. → phase 16.

**"The warehouse enforces foreign keys."**
Most analytical engines treat constraint declarations as documentation.
Integrity is a quality check you run. → phases 02, 10.

**"Streaming is just fast batch."**
Streaming forces event-time reasoning, watermarks, and late-data policy —
questions batch lets you defer (but not escape: see late-arriving-data). → phase 12.

**"Renaming a column is a minor change."**
It is a breaking contract change that silently NULLs downstream metrics.
Add + deprecate + remove, over a window. → phases 10, 18, patterns/data-contracts.

**"Green pipeline = healthy data."**
A job that silently stopped being scheduled is 100% green and 100% stale.
Freshness measures data, not runs. → phase 17.

**"We don't have PII."**
Free-text columns, IPs, and derived tables say otherwise. Scan by value, trace
by lineage, then say it with evidence. → phase 15.

**"More quality rules = more quality."**
A hundred noisy warns train everyone to ignore the one that matters. Start
with keys, money, statuses, freshness. → phase 10.
