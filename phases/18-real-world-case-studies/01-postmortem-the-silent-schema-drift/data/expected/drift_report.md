# Schema Drift Report — orders_feed, week 24 → week 25

**Breaking:** yes (2 columns removed)

| Change | Column | Note |
|---|---|---|
| removed | order_total | referenced by 2 consumer queries |
| removed | currency | referenced by 1 consumer query |
| added | total_amount | likely rename of order_total (positional) — CONFIRM with producer |
| added | currency_code | likely rename of currency (positional) — CONFIRM with producer |
| added | payment_method | genuinely new column |

**Blast radius:** weekly_revenue.sql (order_total, currency), customer_ltv.sql (order_total).
order_counts.sql unaffected.

**Value drift found during fix:** currency arrives as both 'USD' and 'usd' in week 25 —
adapter normalizes with UPPER().
