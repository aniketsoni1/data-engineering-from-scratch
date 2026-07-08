CREATE TABLE mart_marketing_export AS
SELECT s.full_name, s.email, p.users
FROM stg_signups s
JOIN mart_plan_counts p ON s.plan = p.plan;
