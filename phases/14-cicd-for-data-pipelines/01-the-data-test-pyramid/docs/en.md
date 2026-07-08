---
title: The Data Test Pyramid
phase: 14-cicd-for-data-pipelines
lesson: 01-the-data-test-pyramid
tags: [testing, cicd, golden-files, invariants, pytest]
tools: [python, pytest, github-actions]
estimated_time_minutes: 120
difficulty: intermediate
artifact: outputs/artifact.md
---

# The Data Test Pyramid

Software testing has a pyramid; data engineering needs its own, because pipelines fail
in ways functions don't: the code is *correct* and the output is *wrong* — a filter
that quietly drops 4% of rows, an aggregate that drifts a cent per million. This
lesson builds a small MRR pipeline and guards it with all four layers, so you can feel
what each layer catches that the others miss.

## The real-world problem

A one-line change to a date comparison (`<` to `<=`) ships on Friday. Unit tests pass —
the function does exactly what it now says. Three weeks later finance notices monthly
recurring revenue jumped the day the change shipped: subscriptions cancelling *today*
were counted as active *today*. No exception, no failed job, just numbers moving. The
only guard that catches this class of bug is a test that looks at **output data**
against a reviewed expectation — a golden file — plus invariants that make row
accounting explicit.

## Concepts

The four layers, cheapest and most numerous first:

- **L1 — unit**: pure functions (`active_on`, `mrr_by_plan`), no IO, milliseconds.
  This is where *boundary semantics* live: starts-today is active, cancels-today is
  not. Every business-rule edge gets a case here.
- **L2 — component**: one pipeline stage, real files, `tmp_path`, tiny fixtures.
  Catches wiring: encodings, headers, path bugs, the CSV writer's dialect.
- **L3 — data tests**: assertions about *output data*, not code:
  - **invariants** — row conservation (`kept + filtered == inputs`: rows may be
    dropped, never *lost*), key uniqueness, non-negativity of money;
  - **golden files** — byte-compared, *reviewed* expected outputs. A golden diff in a
    PR is a data change made visible. Rule: goldens are regenerated deliberately in
    reviewed commits, never edited to "make CI green".
- **L4 — workflow**: CI runs L1-L3 on every push. This repo's `ci.yml` is the layer —
  and one cheeky test in this lesson asserts that `ci.yml` exists and runs pytest,
  so the pyramid cannot silently lose its top.

## Build it

`code/main.py` has the pipeline (`parse_subscriptions → active_on → mrr_by_plan →
run_pipeline`) and the four reusable invariant helpers (`assert_row_conservation`,
`assert_unique_key`, `assert_non_negative`, `assert_matches_golden`). The test file is
organized by layer with `test_l1_…`/`test_l2_…`/`test_l3_…` prefixes — read it as the
template for every pipeline you own.

```bash
cd phases/14-cicd-for-data-pipelines/01-the-data-test-pyramid/code
python main.py --as-of 2026-06-01
pytest tests/ -v
```

## Use it

Reproduce the opening incident: change `<=` to `<` in `active_on` and rerun. L1's
boundary test fails *and* the golden test fails — two independent alarms for one silent
bug. Then try breaking only the output formatting: L1 stays green, the golden catches
it. That asymmetry is the argument for keeping both.

## Production considerations

- **Fixture discipline**: tiny (8 rows here), committed, and *adversarial* — every
  fixture row should exist to trigger an edge (a cancels-today row, a starts-today
  row…). Random production samples make flaky, unreviewable tests.
- **Golden-file governance**: regenerating goldens is a *data contract change*;
  the diff belongs in the PR body. If regeneration happens weekly, your pipeline has
  a determinism bug, not a testing bug.
- **Row conservation beats row counting.** `count == 6` breaks when fixtures grow;
  `kept + filtered == inputs` is true forever and catches leaks structurally.
- **Speed budget**: the whole pyramid here runs in under a second. If L2 needs a
  warehouse, you've built an L3 integration test — fine, but schedule it, don't gate
  every push on it.
- **The last layer is culture**: a red data test blocks the merge, no overrides
  without a comment. The pyramid only works if its verdicts are binding.

## The artifact

`outputs/artifact.md` — the **Pipeline Testing Playbook**: the four layers as a
decision table ("which layer tests X?"), the invariant helper code, and the golden-file
governance rules.

## Further reading

- This repo's `ci.yml` and `AGENTS.md` testing policy (L4 in the wild)
- Ham Vocke, "The Practical Test Pyramid" — the software original this adapts
