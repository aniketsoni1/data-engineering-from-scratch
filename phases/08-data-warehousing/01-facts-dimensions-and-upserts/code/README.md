# Facts, dimensions & upserts — code

```bash
python main.py            # loads day1 + day2 into _workdir/wh.duckdb
pytest tests/ -v          # 7 tests: SCD1, unknown member, rerun safety
```

The three disciplines: SCD1 upsert that never touches surrogate keys,
delete-then-insert fact loads keyed by batch date (rerun-safe), and the
UNKNOWN member (-1) so unresolvable facts lose *labels*, never *revenue*.
