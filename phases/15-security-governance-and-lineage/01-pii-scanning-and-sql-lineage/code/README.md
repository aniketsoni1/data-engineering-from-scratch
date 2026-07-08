# PII scanning & SQL lineage — code

```bash
python main.py       # scan the sample feed + render the tainted lineage graph
pytest tests/ -v     # 8 tests: Luhn drills, precision, taint closure
```

Scanner: patterns × name hints × Luhn × match rates. Lineage: two regexes
over CREATE TABLE AS files → DAG → transitive taint → Mermaid.
