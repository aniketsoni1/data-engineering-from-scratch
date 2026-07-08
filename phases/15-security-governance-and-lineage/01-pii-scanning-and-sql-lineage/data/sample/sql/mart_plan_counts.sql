CREATE TABLE mart_plan_counts AS
SELECT plan, COUNT(*) AS users
FROM stg_signups
GROUP BY plan;
