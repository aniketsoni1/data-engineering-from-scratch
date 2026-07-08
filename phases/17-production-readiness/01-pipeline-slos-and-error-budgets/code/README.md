# Pipeline SLOs & error budgets — code

```bash
python main.py      # renders the status page; exit 1 if anything is breached
pytest tests/ -v    # 7 tests pinning every metric's arithmetic
```

Four metrics from the run ledger (freshness-of-last-success, success rate,
p95 duration, budget burn) + written rollup rules. The status page doubles
as a CI gate via its exit code.
