# Environment doctor — code

```bash
python main.py            # full check, exit 0 = healthy
python main.py --help
pytest tests/ -v          # 7 tests
```

`main.py` layers: interpreter gate → dependency versions → DuckDB smoke ETL whose
output must equal `data/expected/smoke_summary.csv`. Copy this pattern into any
new project: it is ~100 lines that save hours of "works on my machine".
