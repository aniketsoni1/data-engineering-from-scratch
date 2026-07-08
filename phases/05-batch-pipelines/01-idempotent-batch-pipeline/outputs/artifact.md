# Artifact — Idempotent Job Template & Retrofit Checklist

## The template (pseudo-code skeleton)

```python
def run(logical_date, input_uri, lake_uri, force=False):
    fp = sha256(read(input_uri))
    partition = f"{lake_uri}/date={logical_date}/part.ext"

    if ledger_last_written(logical_date).fingerprint == fp \
            and exists(partition) and not force:
        ledger_append(logical_date, "skipped", fp)
        return  # the free rerun

    rows = deterministic_transform(read(input_uri), logical_date)  # sorted!
    atomic_replace(partition, render(rows))                        # tmp + rename
    ledger_append(logical_date, "written", fp, len(rows))
```

## Retrofit checklist — make an existing job idempotent
- [ ] Output path is a pure function of (dataset, logical_date) — no timestamps in paths
- [ ] Logical date is a **parameter**, never `today()` inside the job
- [ ] Writes are atomic: temp + rename (files) / staged commit (object stores, tables)
- [ ] Semantics are REPLACE, never append (partition overwrite, or DELETE+INSERT by key)
- [ ] Transform is deterministic: stable sort before write; no random, no dict-order luck
- [ ] Run ledger appended every run: date, action, rows, input fingerprint, timestamp
- [ ] Skip when fingerprint matches AND output exists; `--force` flag for operators
- [ ] Chaos test exists: kill mid-write in CI, assert no partial output
- [ ] Rerun test exists: run twice, diff output bytes, expect empty diff

## Operator quick reference
| Situation | Action | Safe? |
|---|---|---|
| Job failed, cause fixed | rerun same logical date | ✅ by design |
| Producer restated a day | rerun that date (fingerprint differs → rewrite) | ✅ |
| Suspected corrupt output | rerun with `--force` | ✅ |
| Need last month again | backfill loop over logical dates | ✅ (see patterns/backfills) |
| Output looks right but ledger says nothing | investigate — someone wrote around the job | ⚠️ |
