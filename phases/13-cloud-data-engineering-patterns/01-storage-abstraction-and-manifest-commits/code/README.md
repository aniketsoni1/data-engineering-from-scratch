# Storage abstraction & manifest commits — code

```bash
python main.py                 # partition → stage snapshot → atomic manifest swap
pytest tests/ -v               # 7 tests incl. torn-commit and bit-rot drills
```

`LocalStore` implements the five-method ObjectStore contract; `write_snapshot`
performs the commit ritual (data first, pointer last); `read_table` reads
manifest-first with checksum verification. Swap in a boto3 adapter and this
is a real cloud lake writer.
