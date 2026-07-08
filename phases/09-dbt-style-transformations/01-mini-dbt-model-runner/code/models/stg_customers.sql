-- staging: rename, type, and lightly clean the raw seed. 1:1 with source grain.
SELECT
    customer_id,
    name                        AS customer_name,
    UPPER(country)              AS country_code,
    CAST(signup_date AS DATE)   AS signup_date
FROM {{ ref('raw_customers') }}
