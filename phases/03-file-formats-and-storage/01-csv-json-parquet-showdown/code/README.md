# Format showdown — code

```bash
python main.py --outdir _workdir   # sizes, parity check, parquet anatomy
pytest tests/ -v                   # 7 tests
```

Key functions: `load_events` (explicit Arrow schema at the boundary),
`convert_all`, `summarize` (DuckDB parity across formats), `parquet_anatomy`.
