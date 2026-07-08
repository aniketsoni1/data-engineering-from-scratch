# Artifact — Pipeline Testing Playbook

## Which layer tests what?
| Failure class | Example | Layer |
|---|---|---|
| Business-rule boundary | cancels-today counted active | L1 unit |
| Type/NULL policy | empty string vs NULL date | L1 unit |
| Wiring & IO | wrong delimiter, missing header, path bug | L2 component |
| Silent row loss | filter drops 4% unaccountably | L3 invariant (conservation) |
| Aggregate drift | MRR moves after "refactor" | L3 golden file |
| Duplicate keys | rerun doubles a dimension | L3 invariant (uniqueness) |
| Broken CI wiring | tests exist but never run | L4 workflow |

## The four invariant helpers (copy into every pipeline repo)
```python
def assert_row_conservation(inputs, kept, filtered):
    assert kept + filtered == inputs, f"row leak: {inputs} != {kept}+{filtered}"

def assert_unique_key(rows, key):
    seen = set()
    for r in rows:
        assert r[key] not in seen, f"duplicate {key}={r[key]!r}"; seen.add(r[key])

def assert_non_negative(rows, col):
    bad = [r for r in rows if r[col] < 0]
    assert not bad, f"{len(bad)} negative {col}"

def assert_matches_golden(actual: Path, golden: Path):
    assert actual.read_text() == golden.read_text(), \
        f"drifted from {golden.name}; regenerate ONLY in a reviewed commit"
```

## Golden-file governance
1. Goldens live in `data/expected/`, named with their parameters (`mrr_by_plan_2026-06-01.csv`).
2. Regeneration is a deliberate script run, committed separately, diff shown in the PR body.
3. A golden edited by hand = incident. A golden regenerated to silence CI = incident with intent.
4. Weekly regenerations mean nondeterminism — fix sorting/rounding/clock injection instead.

## Fixture rules
- Small enough to review (≤ ~20 rows), committed, adversarial by design
- Every row exists to trigger an edge; comment WHY weird rows are weird
- Never sample production into fixtures without scrubbing + shrinking + a reason

## CI gate (L4) minimums
- [ ] pytest (all layers) on every push & PR
- [ ] Lint/format gate (ruff)
- [ ] Data-contract checks for external feeds (schema drift → phase 10 engine)
- [ ] Red data test blocks merge; overrides require a written comment in the PR
