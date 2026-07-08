# Declarative quality rules — code

```bash
python main.py --strict     # run all rules from ../data/sample/rules.yml
pytest tests/ -v            # 8 tests incl. sabotage drills
```

Eight check functions + a dispatcher that converts check errors into failed
results. The YAML is the API; the same engine design guards the sample
pipeline in `pipelines/urban-mobility-weather`.
