# Artifact — CSV Ingestion Defense Checklist

Run this list before putting ANY file-based feed into production. Each item is a
real incident someone had so you don't have to.

## Encoding & bytes
- [ ] Strict UTF-8 first, documented fallback second — and the winning codec is **logged**
- [ ] BOM (`﻿`) stripped before header comparison
- [ ] CRLF vs LF handled by the csv module, not by `str.split("\n")`

## Structure
- [ ] Delimiter sniffed from a bounded sample, with a deterministic fallback
- [ ] Header validated against the expected schema — mismatch fails the batch **loudly**
- [ ] Blank lines skipped; whitespace-only fields stripped before typing
- [ ] Quoted fields containing delimiters/newlines survive round-trips

## Typing
- [ ] Every column coerced to its target type at the edge (int/float/date/str)
- [ ] Locale traps checked: `1,5` vs `1.5`, `01/02/2026` ambiguity → force ISO-8601
- [ ] Empty string vs NULL policy decided and written down
- [ ] Currency: parsed to cents/Decimal, never binary floats, when money matters

## Rejects (the quarantine)
- [ ] Bad rows quarantined with line number, reason, and raw content — never dropped
- [ ] Reject ratio circuit breaker: batch fails above N% rejects
- [ ] Rejects delivered back to the producer automatically (report, not blame)

## Operations
- [ ] Idempotent: re-ingesting the same file produces identical output (see phase 05)
- [ ] File arrival monitored — "no file by 06:00" is an alert, not a surprise
- [ ] Sample of N raw lines archived with every batch for forensics
- [ ] Contract with producer documented: encoding, delimiter, schema, delivery time, SLA

## Reusable core (30 seconds to adopt)

```python
text, codec = detect_encoding(path.read_bytes())
delim       = sniff_delimiter(text)
rows, rejects = [], []
for n, fields in enumerate(csv.reader(io.StringIO(text), delimiter=delim), 1):
    row, reject = coerce_row(fields, SCHEMA, n)
    (rows if row else rejects).append(row or reject)
assert len(rejects) / max(len(rows) + len(rejects), 1) <= MAX_REJECT_RATIO
```
