# Star schema from a flat file — code

```bash
python main.py --outdir _workdir   # builds + verifies + exports the star
pytest tests/ -v                   # 8 tests
```

Read the SQL constants top-to-bottom: load → dims (surrogate keys) → fact →
verification queries (grain, revenue, orphans). `run()` is the reusable driver.
