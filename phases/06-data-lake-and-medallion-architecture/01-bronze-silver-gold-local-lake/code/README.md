# Medallion lake — code

```bash
python main.py          # builds bronze → silver → gold under _workdir/lake
pytest tests/ -v        # 7 tests incl. bronze-immutability fingerprint proof
```

One function per layer, one SQL statement per transformation. The
`lake_fingerprint` helper is the immutability regression test — steal it.
