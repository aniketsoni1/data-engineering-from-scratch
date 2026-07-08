---
title: Resilient API Ingestion
phase: 04-apis-and-data-ingestion
lesson: 01-resilient-api-ingestion
tags: [apis, ingestion, retries, backoff, checkpoints, pagination]
tools: [python, requests]
estimated_time_minutes: 120
difficulty: intermediate
artifact: outputs/artifact.md
---

# Resilient API Ingestion

APIs fail. Not sometimes — *statistically*. A nightly job making 2,000 paginated calls
against an API with 99.9% per-call reliability fails roughly every fourth night. The
difference between a junior and a senior ingestion job is not the happy path (anyone can
call `requests.get` in a loop); it is what happens on attempt two.

## The real-world problem

Your pipeline pulls bike-station data from a partner API: 40 pages nightly. At 02:13 the
API returns `429 Too Many Requests` on page 17. The naive loop crashes; the rerun starts
from page 1, hammers the API harder, hits 429 sooner, and now you're in a retry storm —
your own job is DDoSing your data source. Meanwhile the checkpoint-less rerun refetched
16 pages of data you already had. Every problem in this story has a standard fix, and
they compose into one small client class.

## Concepts

- **Retry budget + exponential backoff.** Retry only *retryable* statuses (429, 5xx),
  wait `base × multiplier^n` between attempts, cap the wait, and *stop* after N attempts.
  Backoff is politeness encoded: it gives a struggling server room to recover.
- **Jitter** randomizes waits slightly so a fleet of clients doesn't retry in lockstep
  (the "thundering herd"). Deterministic in tests, ~20% in production.
- **Fail fast on 4xx.** A 404 or 401 will not improve on retry — that's a contract
  problem, and burning the retry budget on it just delays the alert.
- **Checkpointing** persists `next_page` + accumulated records after every page, so a
  crash resumes instead of restarting. Combined with idempotent writes (phase 05), this
  makes reruns boring — the highest compliment in data engineering.
- **Transport injection.** The client depends on a `Transport` *protocol*, not on the
  network. Tests inject `FixtureTransport` with programmable failures — `{(2, 1): 429}`
  means "page 2 fails its first attempt". Deterministic chaos.
- **Provenance envelopes.** Bronze output wraps each raw record with `source`, `page`,
  `fetched_at`. When someone asks "where did this row come from?" the answer is *in the
  row*.

## Build it

`code/main.py` has four pieces, each ~30 lines:

1. `RetryPolicy.delays()` — the backoff generator: `[0.5, 1.0, 2.0, …]`, capped.
2. `FixtureTransport` — serves `data/sample/api_pages.json` and injects failures on
   demand. This is the offline stand-in for the real network.
3. `PagedClient` — `fetch_page` (retry loop), `fetch_all` (pagination until an empty
   page + checkpoint save/resume). `sleep` is injected: tests assert on the *sequence*
   of waits without waiting.
4. `write_envelopes` — NDJSON with provenance, sorted keys, one record per line.

```bash
cd phases/04-apis-and-data-ingestion/01-resilient-api-ingestion/code
python main.py --out _workdir/stations.ndjson
```

## Use it

Run the tests and read them as a catalog of failure modes:

```bash
pytest tests/ -v
```

`test_retries_through_a_429_then_succeeds` proves no data is lost across a transient
failure. `test_checkpoint_resume_skips_fetched_pages` kills the client mid-run and shows
the rerun never refetches page 1. `test_non_retryable_4xx_fails_fast` proves the client
doesn't waste its budget on hopeless calls. The committed contract
`data/expected/stations.ndjson` pins the exact bronze output byte-for-byte.

## Production considerations

- **Respect `Retry-After`.** When a 429 carries that header, it overrides your backoff —
  the server is telling you exactly how long to wait.
- **Timeouts always.** `requests` without a timeout can hang a worker forever; set
  connect + read timeouts and treat them as retryable.
- **Rate limiting proactively** (token bucket) beats reactive 429 handling; being a
  polite client is cheaper than being a throttled one.
- **Checkpoint storage must survive the worker** — local disk dies with the pod; use
  object storage or a small state table in production.
- **Idempotency downstream**: fetch-side resume plus write-side idempotency (phase 05)
  together give exactly-once *effect* over at-least-once delivery.
- **Secrets hygiene**: API keys come from env/secret managers, never code. This lesson
  needs none by design (Open-Meteo-style keyless APIs are ideal for teaching).

## The artifact

`outputs/artifact.md` — the **API Ingestion Runbook Template**: policy table (statuses ×
action), backoff parameters, checkpoint design, and the questions to ask any new API
before writing a single line of client code.

## Further reading

- Google SRE book, "Handling Overload" — https://sre.google/sre-book/handling-overload/
- AWS Architecture blog: Exponential Backoff And Jitter
- Open-Meteo (keyless API used across this repo) — https://open-meteo.com/
