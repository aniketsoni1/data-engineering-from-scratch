# Artifact — Dimensional Modeling Decision Sheet

Pin this next to every new mart. Fill the grain worksheet BEFORE writing SQL.

## 1. Grain worksheet (mandatory, one sentence each)
- Fact grain: "One row in `fact_____` represents one ______________."
- Source grain: "One row in the source represents one ______________."
- If the two sentences differ → you are aggregating or exploding. Say where, and test it.

## 2. Fact or dimension? Litmus tests
| Question | Fact | Dimension |
|---|---|---|
| Is it an event with a timestamp? | ✅ | |
| Would you SUM/AVG it? | ✅ (measure) | |
| Would you GROUP BY / filter on it? | | ✅ (attribute) |
| Does it change rarely relative to events? | | ✅ |
| Row count grows with business activity? | ✅ | |

## 3. Surrogate key rules
1. Warehouse-minted integers; source systems never see or supply them.
2. Minted in exactly ONE job per dimension (no split-brain key assignment).
3. Natural key kept alongside for lineage + late-arriving lookups.
4. Date dimension may use smart key `YYYYMMDD` — the one blessed exception.
5. Never reuse a key, even after deletes (SCD2 depends on this — see patterns/).

## 4. Verification trio (run after EVERY model change)
```sql
-- 1. Grain preserved
SELECT (SELECT COUNT(*) FROM fact_x) - (SELECT COUNT(*) FROM source_at_same_grain);
-- 2. Measures preserved (adjust to your additive measure)
SELECT ROUND((SELECT SUM(m) FROM fact_x) - (SELECT SUM(m_expr) FROM source), 2);
-- 3. Zero orphans, one per FK
SELECT COUNT(*) FROM fact_x f LEFT JOIN dim_y d USING (y_key) WHERE d.y_key IS NULL;
```
All three must return 0. Wire them into CI (phase 10 makes them declarative rules).

## 5. Smells
- Text descriptions in the fact table → move to a dimension.
- COUNT(DISTINCT natural_key) in dashboards → your dimension is missing or unused.
- Snowflaked chains (`dim_product → dim_subcat → dim_cat`) → flatten unless truly huge.
- A "misc" JSON column in the fact → un-modeled requirements hiding from review.
