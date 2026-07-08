-- finance weekly revenue rollup
SELECT order_date, SUM(order_total) AS revenue
FROM orders_feed
WHERE currency = 'USD'
GROUP BY order_date;
