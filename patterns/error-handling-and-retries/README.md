# Pattern — Error Handling & Retries

**Problem.** Pipelines that retry everything (burning budgets on hopeless 404s,
dead-lettering entire outages record-by-record) or retry nothing (paging humans
for every network blip). Both come from skipping the taxonomy.

**Solution.** Classify first: **transient** → bounded backoff+jitter retries;
**permanent** → dead-letter the record with full context, keep the batch moving;
**systemic** → abort loudly, page a human. Mechanics: a `@retry` decorator with
exception filtering + injected sleep, and a `DeadLetterQueue` (NDJSON quarantine).

**Files.** `example.py`, `test_error_handling.py` (6 tests incl. the
zero-wasted-retries proof and the transient-aborts-batch semantics).

## Production notes
- The retry_on tuple is the taxonomy made executable. Review it like a firewall
  rule — adding `Exception` to it is how outages become silent data loss.
- DLQ entries need enough context to REPLAY: record + error + stage (+ batch id
  in production). A DLQ nobody drains is a landfill: alert on depth and age.
- Batch semantics matter: one bad record must not kill 10M good ones (dead-letter
  it), but a down warehouse must not dead-letter 10M good records (abort).
  The last two tests pin exactly this line.
- Idempotency (phase 05 / patterns/idempotent-pipelines) is what makes retries
  SAFE, not just possible. Retry + non-idempotent write = duplicates on schedule.
- This decorator is ~30 lines for teaching; `tenacity` is the production library
  with the same shape.
