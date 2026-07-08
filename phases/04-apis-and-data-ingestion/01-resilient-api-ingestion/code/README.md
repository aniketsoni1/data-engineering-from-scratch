# Resilient API ingestion — code

```bash
python main.py --out _workdir/stations.ndjson
pytest tests/ -v   # 7 tests, all offline & deterministic
```

Architecture: `Transport` protocol (inject `FixtureTransport` offline,
`requests`-based transport in production) → `PagedClient` (retry budget,
exponential backoff, checkpoint resume) → `write_envelopes` (bronze NDJSON
with provenance). The injectable `sleep` is what makes backoff testable.
