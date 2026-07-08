---
title: The Idempotent Batch Pipeline
phase: 05-batch-pipelines
lesson: 01-idempotent-batch-pipeline
tags: [batch, idempotency, atomic-writes, manifests, reruns]
tools: [python]
estimated_time_minutes: 120
difficulty: intermediate
artifact: outputs/artifact.md
---

# The Idempotent Batch Pipeline

The most important property of a production pipeline is not speed. It is that **running
it twice is safe**. Once reruns are free, everything else about operating pipelines —
retries, backfills, disaster recovery, even onboarding — becomes dramatically simpler.
This lesson builds the three mechanisms that buy that property.

## The real-world problem

Friday, 18:40. The daily revenue job crashed halfway through writing its output. The
on-call engineer reruns it. Now the partition contains each row twice — the job *appends*.
Finance's Monday dashboard shows revenue up 96%, someone announces it in Slack, and the
correction email is read by the CFO. The engineer didn't make a mistake — the pipeline's
design made the mistake inevitable. An idempotent pipeline turns that same rerun into a
non-event: same input, same output, no matter how many times, no matter where it died.

## Concepts

- **Idempotency**: `f(x)` run N times has the same effect as run once. For batch jobs
  the practical recipe is *deterministic output location + overwrite semantics*.
- **Atomic writes**: write to a temp file, then `os.replace()` — a rename the OS
  guarantees atomic on the same filesystem. Readers see the old file or the new file,
  never 40% of the new file. (Cloud equivalent: multipart upload + final commit.)
- **Logical date ≠ wall-clock date.** The partition key is the *data's* date
  (`date=2026-02-03`), passed as a parameter. That is what makes Tuesday's job safely
  rerunnable on Thursday, and backfills (see `patterns/backfills`) trivially expressible.
- **Run ledger**: an append-only NDJSON audit log. Each entry: run date, action,
  row count, input SHA-256. The fingerprint enables the cheapest optimization in data
  engineering: *same input + output exists ⇒ do nothing.*
- **Overwrite, never append.** Appending makes every rerun a data corruption. Partition
  replacement makes every rerun a refresh.

## Build it

`code/main.py`, top to bottom:

1. `fingerprint_file` — SHA-256 identity of the input batch.
2. `atomic_write_text` — the tmp + `os.replace` dance, with guaranteed temp cleanup
   (the test literally explodes mid-render and checks nothing is left behind).
3. `select_day` + `render_partition` — deterministic filter and byte-stable rendering
   (sorted rows, fixed column order) so identical input yields identical *bytes*.
4. `run_batch` — the decision core: skip / write / force, always ledgered.

```bash
cd phases/05-batch-pipelines/01-idempotent-batch-pipeline/code
python main.py --run-date 2026-02-03 --lake _workdir/lake
python main.py --run-date 2026-02-03 --lake _workdir/lake   # → skipped
```

## Use it

Read the tests as an operations drill:

- `test_rerun_with_same_input_is_a_skip` — the free rerun.
- `test_changed_input_overwrites_partition_not_appends` — the producer restates the
  day; the partition is *replaced*, row count goes 4 → 5, not 4 → 9.
- `test_crash_mid_write_leaves_no_partial_partition` — the render explodes; the
  target file does not exist and no temp junk survives.
- `test_double_run_produces_identical_lake_bytes` — byte-level determinism, the
  strictest useful definition of "same output".

## Production considerations

- **Idempotency is a contract with your orchestrator.** Airflow/GitHub Actions retries
  assume tasks are rerunnable; a non-idempotent task turns every infrastructure hiccup
  into a data incident.
- **`os.replace` is atomic per filesystem** — temp file and target must live on the same
  mount. On object stores, use write-then-rename-key or a manifest commit instead.
- **Ledgers double as lineage**: "which input produced this partition?" is one grep.
  In bigger systems this becomes a run-metadata table (see phase 17's SLO lesson).
- **Skip logic must check output existence too** (ledger says written + file deleted =
  rewrite). The ledger records history; the filesystem is the current state.
- **Late/restated data**: partition overwrite handles restatements of *this* partition;
  late rows belonging to *older* partitions need the late-arriving-data pattern.

## The artifact

`outputs/artifact.md` — the **Idempotent Job Template**: a checklist + skeleton to make
any existing batch job rerun-safe in under an hour.

## Further reading

- `patterns/idempotent-pipelines` and `patterns/backfills` in this repo
- Maxime Beauchemin, "Functional Data Engineering" (the classic essay)
