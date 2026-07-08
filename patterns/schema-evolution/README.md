# Pattern — Schema Evolution

**Problem.** A year-old dataset holds files written under three schema versions.
Readers crash on the old files, or worse, silently misalign columns.

**Solution.** Two tools: a **change classifier** (added / promoted = safe;
removed / narrowed / renamed = breaking) to gate producer changes, and a
**target-schema reader** that reads heterogeneous files as one table — missing
columns become NULLs, safe promotions cast up, lossy casts raise.

**Files.** `example.py`, `test_schema_evolution.py` (5 tests).

## Production notes
- Renames are breaking, full stop. Model them as add + deprecate + remove over
  a window (and see `phases/18` for what happens otherwise).
- The classifier belongs in the PRODUCER's CI: breaking diffs fail the build
  unless a version bump + migration note accompany them (see `patterns/data-contracts`).
- Table formats (Iceberg/Delta) implement exactly this reader behavior natively —
  column-ID-based, so renames become safe. This pattern is what you do on plain Parquet.
- Keep a `schema_version` column or file-level metadata; debugging "which files
  are v1?" via min/max stats is archaeology.
