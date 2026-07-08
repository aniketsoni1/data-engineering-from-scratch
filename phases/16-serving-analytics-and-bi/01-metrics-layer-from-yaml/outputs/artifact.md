# Artifact — Metric Definition Template & Review Checklist

## The template (every metric fills ALL fields)
```yaml
- name: net_revenue                # snake_case, no v2 without a deprecation plan
  description: Revenue minus refunds — THE number finance reports.
  owner: finance-analytics         # a TEAM, not a person
  expr: ROUND(SUM(revenue) - SUM(refunds), 2)
  dimensions: [order_date, region, channel]   # the ALLOWED group-bys, exhaustive
  filter: null                     # canonical WHERE, if the metric implies one
  additivity: additive             # additive | semi-additive | ratio (never re-average)
  tests:
    hand_check: "2026-06 eu = 21252.25"       # one human-verified value, forever
```

## Review checklist (before any metric merges)
- [ ] Description a non-analyst understands; no circular definitions
- [ ] Owner team assigned and aware
- [ ] expr uses SUM-of-components for ratios (grep for AVG( — justify every hit)
- [ ] dimensions list is exhaustive and intentional (what's absent is a decision)
- [ ] Baked-in filter vs consumer filter decided explicitly
- [ ] One hand-computed test value committed
- [ ] Coarsest-grain value added to the contract export file
- [ ] Renames/redefinitions: versioned name + deprecation window + announcement

## Consumer rules
1. Dashboards, exports, APIs, notebooks: ALL numbers via the layer. A hand-written
   aggregate in a dashboard is a bug even when it's right.
2. A consumer needing a new dimension asks for a definition change (reviewed),
   not a workaround query.
3. Ratio metrics are recomputed, never averaged, at every grain. The layer makes
   this automatic; humans must stop "fixing" it in spreadsheets.

## Smells that mean the layer is failing socially
- The phrase "my numbers" in a meeting
- A dashboard JSON with SQL strings inside
- Two metrics whose descriptions differ only by tense
- A metric with no owner answering a finance question
