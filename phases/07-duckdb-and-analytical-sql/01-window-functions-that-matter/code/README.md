# Window functions that matter — code

```bash
python main.py --pattern dedup      # QUALIFY ROW_NUMBER() = 1
python main.py --pattern sessions   # gaps-and-islands sessionization
pytest tests/ -v                    # 7 tests
```

Five SQL constants, five patterns: dedup, running total, moving average
(watch the frame clause), top-N per group, sessionization (LAG + cumulative
SUM). Python is deliberately thin — the OVER clauses are the content.
