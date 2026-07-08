# Artifact — API Ingestion Runbook Template

Copy per API integration; fill every blank BEFORE writing client code.

## 1. Source contract
| Field | Value |
|---|---|
| Base URL / auth style | |
| Rate limit (documented) | req/min: ____ burst: ____ |
| Pagination style | page-number / cursor / offset / link-header |
| End-of-data signal | empty page / `has_more:false` / 204 |
| `Retry-After` honored? | yes / no |
| Idempotent reads? | yes / no |
| Data license / ToS notes | |

## 2. Status → action policy (defaults; adjust with evidence)
| Status | Action |
|---|---|
| 200 | consume |
| 408, 429, 500, 502, 503, 504 | retry with backoff (429: honor Retry-After) |
| 400, 401, 403, 404, 422 | fail fast → alert; a retry cannot fix a contract |
| timeout / connection error | retry with backoff |
| anything else | fail fast, capture body for forensics |

## 3. Backoff parameters
```
max_attempts = 4        # total tries per page
base_delay   = 0.5 s
multiplier   = 2.0
max_delay    = 8 s
jitter       = ±20 %    # 0 in tests
```

## 4. Checkpoint design
- Persist after EVERY page: `{"next_page": N, "records": [...]}` (or cursor token)
- Storage that survives the worker (object store / state table), keyed by run_id + source
- Resume = load checkpoint if present; delete checkpoint on successful completion

## 5. Bronze envelope (wrap, don't transform)
```json
{"source":"api://provider/endpoint","fetched_at":"2026-01-20T00:00:00Z","page":3,"record":{...raw...}}
```

## 6. Pre-launch checklist
- [ ] Timeouts set (connect + read); no unbounded hangs
- [ ] Retry budget finite; 4xx fails fast; 429 honors Retry-After
- [ ] Backoff has jitter in production
- [ ] Checkpoint tested by killing the job mid-run (chaos test in CI)
- [ ] Envelope carries source, fetched_at, page/cursor
- [ ] Secrets from env/manager; repo greps clean
- [ ] Fixture transport committed so tests run offline forever
