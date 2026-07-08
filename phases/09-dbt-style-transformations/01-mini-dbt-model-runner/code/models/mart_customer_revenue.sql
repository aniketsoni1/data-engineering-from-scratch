-- mart: one row per customer with completed revenue. Business logic lives HERE,
-- once — not in four dashboards with four slightly different WHERE clauses.
SELECT
    c.customer_id,
    c.customer_name,
    c.country_code,
    COUNT(o.order_id) FILTER (WHERE o.status = 'completed')      AS completed_orders,
    COALESCE(SUM(o.amount) FILTER (WHERE o.status = 'completed'), 0) AS completed_revenue
FROM {{ ref('stg_customers') }} c
LEFT JOIN {{ ref('stg_orders') }} o USING (customer_id)
GROUP BY c.customer_id, c.customer_name, c.country_code
ORDER BY c.customer_id
