# Data Quality Report

*As of 2026-06-05 — 9/10 checks passed, 0 critical failure(s).*

| Status | Severity | Dataset | Check | Observed |
|---|---|---|---|---|
| ✅ | critical | orders | `not_null(order_id, customer_id, amount)` | 0 null values |
| ✅ | critical | orders | `unique(order_id)` | 0 duplicate keys |
| ⚠️ | warn | orders | `accepted_values(status)` | 1 rows outside ['completed', 'pending', 'returned'] |
| ✅ | critical | orders | `row_count_between(5, 100000)` | 8 rows |
| ✅ | critical | orders | `freshness(ordered_at <= 30d)` | newest is 1 days old (as of 2026-06-05) |
| ✅ | warn | orders | `no_duplicate_rows` | 0 surplus duplicate rows |
| ✅ | critical | orders | `schema(exact columns)` | matches |
| ✅ | critical | orders | `referential_integrity(customer_id -> customers.customer_id)` | 0 orphan rows |
| ✅ | critical | customers | `unique(customer_id)` | 0 duplicate keys |
| ✅ | critical | customers | `not_null(customer_id, name)` | 0 null values |
