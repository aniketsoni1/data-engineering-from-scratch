# Pattern — Partitioning Strategies

**Problem.** Too coarse: every dashboard query scans the whole dataset. Too fine:
millions of KB-sized files and per-file overhead eats the savings (small-files
disease, lesson 03). Teams pick keys by folklore.

**Solution.** Arithmetic: partitions ≈ ∏ key cardinalities; judge avg partition
size against a 16 MB–1 GB window; choose the FINEST plan that stays "good"
(max pruning without fragmenting); quantify payoff with the pruning ratio.

**Files.** `example.py`, `test_partitioning.py` (6 tests over a realistic
500 GB/year scenario where `date×country` wins and `+hour` face-plants).

## Production notes
- Partition on what queries FILTER (usually event date — phase 06's rule),
  never on high-cardinality ids (user_id partitioning is a support ticket generator).
- Skewed keys break the averages: one country holding 60% of data makes the
  "average" partition a lie. Check p95 partition size, not just the mean.
- Volumes grow — re-run the arithmetic yearly; adding a second key later is a
  rewrite, so leave headroom.
- Under ~10 GB total, partitioning is usually theater: modern engines with
  row-group stats prune fine within single files.
- Modern table formats add hidden partitioning + clustering/z-order; the sizing
  arithmetic here still decides whether they'll help.
