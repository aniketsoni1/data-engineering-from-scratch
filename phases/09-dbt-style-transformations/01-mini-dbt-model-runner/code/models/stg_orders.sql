-- staging: typed orders; keep ALL statuses (filtering is a mart decision).
SELECT
    order_id,
    customer_id,
    status,
    CAST(amount AS DECIMAL(10, 2)) AS amount,
    CAST(ordered_at AS DATE)       AS ordered_at
FROM {{ ref('raw_orders') }}
