CREATE TABLE stg_signups AS
SELECT user_id, full_name, email, plan
FROM raw_signups;
