# DAG orchestrator — code

```bash
python main.py --fail-transform   # watch retries + the skip cascade
python main.py --resume           # only the failed tail re-runs
pytest tests/ -v                  # 7 tests incl. storage-sabotage resume drill
```

`Dag` (registration + validation) and `Orchestrator` (retries, skip cascade,
state-per-task, resume). The example DAG communicates via files in
`workdir/` — the design rule that makes resume sound.
