# Artifact — Window Function Pattern Library

Copy, rename columns, ship. Traps annotated with ⚠.

## 1. Deduplication (keep exactly one per key)
```sql
SELECT * FROM src
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY business_key            -- ⚠ the KEY is a business decision
    ORDER BY updated_at DESC, id         -- ⚠ latest-wins? first-wins? + tiebreaker!
) = 1;
-- Postgres (no QUALIFY): wrap in a subquery and filter rn = 1
```

## 2. Running total
```sql
SUM(x) OVER (ORDER BY d
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
-- ⚠ spell out the frame: the DEFAULT frame is RANGE, which merges tied ORDER BY values
```

## 3. Moving average (trailing k rows)
```sql
AVG(x) OVER (ORDER BY d
    ROWS BETWEEN {k-1} PRECEDING AND CURRENT ROW)
-- ⚠ ROWS ≠ days. Sparse dates? Join a calendar spine first, then window.
-- ⚠ first k-1 rows average fewer points — decide: accept, NULL out, or require full frame
```

## 4. Top-N per group
```sql
SELECT * FROM src
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY grp ORDER BY metric DESC, id) <= :n
-- ROW_NUMBER = exactly N; RANK = ties may exceed N; DENSE_RANK = podium places
```

## 5. Sessionization (gaps & islands)
```sql
WITH flags AS (
  SELECT *,
         CASE WHEN ts - LAG(ts) OVER (PARTITION BY user_id ORDER BY ts)
                   <= INTERVAL '30 minutes'
              THEN 0 ELSE 1 END AS new_session
  FROM events
)
SELECT *,
       SUM(new_session) OVER (PARTITION BY user_id ORDER BY ts) AS session_id
FROM flags;
-- ⚠ LAG of the first row is NULL → CASE falls to ELSE 1 → first session = 1. Keep it that way.
-- Generalizes to: outage windows, login streaks, sensor dropouts, shift detection.
```

## Review checklist for any OVER clause
- [ ] PARTITION BY = the comparison group you intend (not just "what was handy")
- [ ] ORDER BY has a deterministic tiebreaker
- [ ] Frame spelled out explicitly when any frame-sensitive fn is used (SUM/AVG/…)
- [ ] Dedup choice (first/latest wins) documented next to the SQL
- [ ] Skew considered: largest partition fits the worker's memory
