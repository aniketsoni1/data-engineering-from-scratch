-- growth team LTV model input
SELECT customer_id, SUM(order_total) AS lifetime_value
FROM orders_feed
GROUP BY customer_id;
