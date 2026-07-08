-- ops dashboard: volume only, no money columns
SELECT order_date, COUNT(*) AS orders
FROM orders_feed
GROUP BY order_date;
