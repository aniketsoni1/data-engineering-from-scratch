# Capstone launchpad — code

```bash
python main.py                                        # validate all capstones/
python main.py --assess ../data/sample/example_assessment.yml
pytest tests/ -v                                      # 7 tests (incl. real capstones/)
```

`validate_capstone` enforces the scaffold contract; `score_rubric` turns a
0-4 self-assessment into a weighted verdict (ship it / polish / rework).
