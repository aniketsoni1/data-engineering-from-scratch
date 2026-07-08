# Rock-solid CSV ingestion — code

```bash
python main.py --input ../data/sample/messy_orders.csv --outdir _workdir
pytest tests/ -v   # 9 tests
```

Layers: `detect_encoding` → `sniff_delimiter` → `coerce_row` → `ingest` →
`write_outputs` (clean + rejects). The reject quarantine plus the reject-ratio
circuit breaker is the reusable production pattern here.
