# Idempotent batch pipeline — code

```bash
python main.py --run-date 2026-02-03 --lake _workdir/lake
python main.py --run-date 2026-02-03 --lake _workdir/lake   # → "skipped"
pytest tests/ -v   # 7 tests incl. a mid-write crash
```

The three mechanisms: `atomic_write_text` (tmp + os.replace),
partition-overwrite keyed by logical date, and the append-only `_ledger.ndjson`
with input fingerprints. Together: reruns are free and safe.
