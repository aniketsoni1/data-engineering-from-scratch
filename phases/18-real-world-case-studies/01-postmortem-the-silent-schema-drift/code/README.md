# Postmortem: silent schema drift — code

```bash
python main.py      # detect → blast radius → adapter → parity, end to end
pytest tests/ -v    # 7 tests replaying the incident timeline
```

Four functions to keep: `diff_schemas` (with humble rename heuristics),
`blast_radius`, `build_adapter` (old contract over new feed, one choke
point), `verify_recovery` (close incidents with arithmetic).
