# The data test pyramid — code

```bash
python main.py --as-of 2026-06-01
pytest tests/ -v      # 8 tests, labeled test_l1_/l2_/l3_/l4_ by layer
```

The pipeline is deliberately ordinary; the value is the four invariant
helpers (`assert_row_conservation`, `assert_unique_key`,
`assert_non_negative`, `assert_matches_golden`) and the layer-labeled test
file — copy both into every pipeline you own.
