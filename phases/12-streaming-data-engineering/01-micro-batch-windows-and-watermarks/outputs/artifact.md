# Artifact — Streaming Design Decision Sheet

Answer all seven IN WRITING before building. "We'll see" is how numbers change after
publication.

## 1. Window type
| Need | Window |
|---|---|
| per-minute/hour/day counts | tumbling (this lesson) |
| "last 5 min, updated every 1" | sliding/hopping |
| user activity bursts | session (gap-based — phase 07's sessionization, streamed) |

## 2. Allowed lateness (the latency/completeness dial)
- Dashboard: seconds-to-minutes. Billing: hours-to-days with corrections.
- Write it into the data contract; consumers must know when numbers are FINAL.

## 3. Late-data policy (choose one, explicitly)
- [ ] Side output → downstream reconciliation job (default; this lesson)
- [ ] Re-emit corrected window with a version/correction flag
- [ ] Drop, but count drops in a metric with an alert threshold
- Never: silently merge into published windows.

## 4. State
- What exactly is in state? (this lesson: open windows, closed keys, max event time)
- Where does it checkpoint? How big can it grow? What bounds it (TTL/window GC)?

## 5. Replay & determinism
- Same input stream ⇒ same output, byte-for-byte (test exists?)
- Source replayable from offset/date? For how long (retention)?

## 6. Ordering assumptions
- Within a key? Across keys? Document what the source guarantees — then design
  as if it occasionally lies (it will).

## 7. Metrics that page someone
- late events / minute (producer clock or buffering broke)
- watermark lag vs wall clock (pipeline falling behind)
- open-window count (state leak / key explosion)

## The invariant to test in ANY implementation
Closed windows never change. Prove it: send a too-late event, assert the
closed aggregate is byte-identical and the event is in the side output.
