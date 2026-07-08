# Pattern — Data Contracts

**Problem.** Producers change feeds; consumers find out from broken dashboards
(the full horror story: `phases/18-real-world-case-studies`). "We emailed about
it" is a process hope, not a control.

**Solution.** A versioned contract document (columns, types, nullability,
semantic constraints, owner) enforced twice: `validate_batch` on the consumer
side at ingestion, `classify_contract_change` in the producer's CI with semver
discipline — additive nullable columns = minor; removals, type changes,
withdrawn NOT NULLs = major + migration window.

**Files.** `example.py`, `test_data_contracts.py` (6 tests).

## Production notes
- Contracts live in a repo BOTH parties can see; changes are PRs with the
  consumer team as required reviewers. Tooling exists (e.g. schema registries
  for streaming) — this pattern is the vendor-free core.
- The contract's real value is the OWNER field: someone answers the phone.
- Constraint checks here overlap with quality rules (phase 10) on purpose:
  contracts check the border at handoff; quality rules watch your own layers.
- Batch rejection policy: reject the batch on structural violations
  (missing/undeclared columns), quarantine rows on value violations —
  the lesson 01-01 split, applied at the org boundary.
