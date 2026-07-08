# Artifact — Warehouse Load Runbook

## Nightly order of operations (never reorder)
1. Load/refresh reference dimensions (products, calendars, orgs)
2. Stage the batch (truncate + load staging; staging is disposable)
3. Upsert business dimensions (SCD1/SCD2 per table policy)
4. Load facts (delete-then-insert by batch key, UNKNOWN fallback for missed lookups)
5. Run parity + integrity checks; publish metrics; alert on thresholds

## SCD decision table (per dimension, written down, reviewed)
| Question | SCD1 (overwrite) | SCD2 (history rows) |
|---|---|---|
| Do analysts ask "as of when"? | no | yes |
| Regulatory need for history? | no | yes |
| Attribute churn rate | any | low-moderate (else table explodes) |
| Implementation | UPDATE + INSERT | expire row + insert new version (see patterns/) |

## UNKNOWN member policy
- Key `-1` exists in EVERY dimension, created idempotently at DDL time
- Fact loads use `COALESCE(dim_key, -1)` — never INNER JOIN away revenue
- Monitor: `SELECT COUNT(*) FROM fact WHERE any_key = -1` — alert > 0.5% of batch
- Heal: load the missing dimension row, then repoint or reprocess affected dates

## Post-load parity queries (copy-paste, adapt names)
```sql
-- 1. Batch grain: staged rows = loaded rows for the batch date
SELECT (SELECT COUNT(*) FROM stg) - (SELECT COUNT(*) FROM fact WHERE batch_date = :d);
-- 2. Money parity to the cent
SELECT ROUND((SELECT SUM(qty*price) FROM stg) - (SELECT SUM(amount) FROM fact WHERE batch_date = :d), 2);
-- 3. Key hygiene: no orphans besides UNKNOWN
SELECT COUNT(*) FROM fact f LEFT JOIN dim d USING (k) WHERE d.k IS NULL;
-- 4. Dimension uniqueness
SELECT natural_key, COUNT(*) FROM dim GROUP BY 1 HAVING COUNT(*) > 1;
-- 5. UNKNOWN pressure
SELECT COUNT(*) FILTER (WHERE product_key = -1) * 100.0 / COUNT(*) FROM fact WHERE batch_date = :d;
```

## Rerun safety checklist
- [ ] Fact load is DELETE+INSERT (or MERGE) keyed by batch/logical date
- [ ] Dimension inserts are guarded by anti-join on natural key
- [ ] Surrogate keys minted by sequence, in one writer, never MAX()+1
- [ ] Running the loader twice back-to-back changes nothing (test exists)
- [ ] Money columns are DECIMAL, not FLOAT
