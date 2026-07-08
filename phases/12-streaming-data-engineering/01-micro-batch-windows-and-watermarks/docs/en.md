---
title: Micro-Batches, Windows & Watermarks
phase: 12-streaming-data-engineering
lesson: 01-micro-batch-windows-and-watermarks
tags: [streaming, windows, watermarks, late-data, event-time]
tools: [python]
estimated_time_minutes: 150
difficulty: advanced
artifact: outputs/artifact.md
---

# Micro-Batches, Windows & Watermarks

Streaming has a reputation for being batch's scarier sibling, but its hard parts are
three *ideas*, not three clusters: event time vs processing time, windows, and
watermarks. This lesson implements all three as a pure state machine — no Kafka, no
Flink, no Docker — so the semantics have nowhere to hide. (When you *do* want the
infrastructure, `docker/docker-compose.streaming.yml` in this repo starts a local
Redpanda to point this same logic at.)

## The real-world problem

Product wants "clicks per minute" on a live dashboard. Easy — until reality arrives out
of order: a mobile client on a subway buffers events and uploads them 90 seconds late.
Naive per-minute counting either (a) waits forever to be sure nothing else is coming —
the dashboard is no longer live — or (b) emits counts immediately and silently *changes
published numbers* when stragglers arrive. Finance screenshots a number; an hour later
the same minute reads differently. The streaming trade-off is exactly this: **latency
vs completeness**, and the watermark is the dial.

## Concepts

- **Event time vs processing time.** `ts` inside the event says when it happened;
  batch arrival order says when you learned about it. Every streaming bug lives in the
  gap. (The sample data encodes the gap: batch 2 carries an event from before batch 1's
  newest.)
- **Tumbling windows** — fixed, non-overlapping event-time buckets. Assignment is
  arithmetic — `epoch - (epoch % 60)` — which is why it's testable in one line.
- **Watermark** = max event time seen − allowed lateness: a *claim* that older data has
  (probably) all arrived. Windows whose end falls below the watermark **close**: their
  aggregates become final and emittable.
- **Late data policy.** An event for a closed window cannot be silently merged —
  the number was already published. It routes to a **side output** (`late_events`) for
  explicit handling: recompute downstream, log, or drop-with-metrics. Deciding is a
  product conversation; *having the side output* is engineering.
- **Micro-batching** (Spark's model) processes the stream as small batches through a
  pure `(state, batch) → state` function — which makes replay deterministic, and
  determinism is what lets you test a streaming engine with pytest at all.

## Build it

`code/main.py`: `Event` / `StreamState` (with `watermark()`), `window_key` (the
arithmetic), `process_batch` (route → aggregate → advance watermark → close windows —
*in that order*; the order is load-bearing and one test exists purely to pin it), and
`run_stream` (fold + end-of-stream flush).

```bash
cd phases/12-streaming-data-engineering/01-micro-batch-windows-and-watermarks/code
python main.py --lateness 30
```

## Use it

Follow two events through the machine. `e06` (10:00:40) arrives in batch 2 — *late in
processing time* — but window 10:00 is still open (watermark hasn't passed its end), so
it counts normally: the window totals 4 events/6 clicks. `e10` (10:00:10) arrives in
batch 3, long after window 10:00 closed: it lands in `late_events`, and the committed
contract proves the closed window's numbers never moved. That pair — accepted
straggler vs rejected latecomer — *is* the watermark, experienced.

## Production considerations

- **Allowed lateness is a business dial, not a technical constant.** 30 seconds keeps
  dashboards snappy; billing pipelines might allow days and re-emit corrections.
  Whatever you choose, publish it as part of the data contract.
- **Late-event volume is a first-class metric.** A spike means a producer's clock or
  buffer broke — alert on it (phase 10's engine can watch the side output).
- **State must survive restarts** in real systems — Flink checkpoints, Spark's state
  store. Our `StreamState` is the schema of exactly what they persist.
- **Exactly-once is a chain**: replayable source + deterministic processing +
  idempotent sink (phases 04, 12, 05 respectively). Any weak link downgrades the whole
  pipeline to at-least-once.
- **Clock skew**: never mix `datetime.now()` into event-time logic. The watermark
  advances on *event* time only — the engine has no wall clock, and that is a feature.

## The artifact

`outputs/artifact.md` — the **Streaming Design Decision Sheet**: the seven questions
(window type, lateness, late policy, state, replay, ordering, metrics) to answer before
building any streaming job, with defaults.

## Further reading

- Tyler Akidau, "The World Beyond Batch: Streaming 101 & 102" (the canonical essays)
- Spark Structured Streaming & Flink docs on watermarks (recognize this lesson)
