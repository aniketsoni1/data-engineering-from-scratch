# Micro-batch windows & watermarks — code

```bash
python main.py --lateness 30    # windows close, e10 routes to the side output
pytest tests/ -v                # 8 tests pinning the semantics
```

Pure state machine: `(StreamState, batch) → StreamState`. The processing
order inside `process_batch` (route → advance watermark → close) is
load-bearing — one test exists only to pin it.
