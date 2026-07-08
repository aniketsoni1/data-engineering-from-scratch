# Mini dbt — code

```bash
python main.py     # seed → run models in DAG order → schema tests
pytest tests/ -v   # 7 tests incl. cycle detection and sabotaged seeds
```

`main.py` is the runner; the *project* is `models/*.sql` + `models/schema.yml`
+ seeds in `../data/sample/`. Swap in your own models and it still works.
