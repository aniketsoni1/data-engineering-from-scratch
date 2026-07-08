# Metrics layer from YAML — code

```bash
python main.py --metric net_revenue --by region
pytest tests/ -v    # 7 tests incl. hand-verified values
```

`metrics.yml` (definitions) → `compile_metric` (validated SQL) →
`run_metric` / `export_all` / `render_dashboard` (three consumers, one truth).
