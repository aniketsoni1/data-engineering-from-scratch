"""Refactor a flat sales extract into a star schema, verifiably losslessly.

    raw_sales (wide CSV)
        ├── dim_customer   (surrogate customer_key)
        ├── dim_product    (surrogate product_key)
        ├── dim_date       (date_key = YYYYMMDD int)
        └── fact_orders    (one row per order line, FKs + measures only)

Every SQL statement is a module constant: the SQL *is* the lesson.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_CSV = LESSON_DIR / "data" / "sample" / "flat_sales.csv"

SQL_LOAD = """
    CREATE OR REPLACE TABLE raw_sales AS
    SELECT * FROM read_csv_auto(?, header = true);
"""

# Surrogate keys via ROW_NUMBER over the natural key: deterministic for a
# given input, dense, and warehouse-owned (the source system never sees them).
SQL_DIM_CUSTOMER = """
    CREATE OR REPLACE TABLE dim_customer AS
    SELECT
        ROW_NUMBER() OVER (ORDER BY customer_email)   AS customer_key,
        customer_email,
        customer_name,
        customer_city
    FROM (SELECT DISTINCT customer_email, customer_name, customer_city FROM raw_sales);
"""

SQL_DIM_PRODUCT = """
    CREATE OR REPLACE TABLE dim_product AS
    SELECT
        ROW_NUMBER() OVER (ORDER BY product_sku)      AS product_key,
        product_sku,
        product_name,
        category,
        unit_price
    FROM (SELECT DISTINCT product_sku, product_name, category, unit_price FROM raw_sales);
"""

# A date dimension: the smart key YYYYMMDD is the one acceptable "meaningful"
# surrogate — sortable, partition-friendly, human-debuggable.
SQL_DIM_DATE = """
    CREATE OR REPLACE TABLE dim_date AS
    SELECT
        CAST(strftime(order_date, '%Y%m%d') AS INTEGER) AS date_key,
        order_date,
        EXTRACT(year  FROM order_date)                  AS year,
        EXTRACT(month FROM order_date)                  AS month,
        EXTRACT(day   FROM order_date)                  AS day,
        strftime(order_date, '%A')                      AS day_name,
        EXTRACT(isodow FROM order_date) IN (6, 7)       AS is_weekend
    FROM (SELECT DISTINCT order_date FROM raw_sales)
    ORDER BY date_key;
"""

# The fact keeps ONLY keys and measures. Descriptions live in dimensions.
SQL_FACT = """
    CREATE OR REPLACE TABLE fact_orders AS
    SELECT
        r.order_id,
        c.customer_key,
        p.product_key,
        CAST(strftime(r.order_date, '%Y%m%d') AS INTEGER) AS date_key,
        r.quantity,
        ROUND(r.quantity * r.unit_price, 2)               AS amount
    FROM raw_sales r
    JOIN dim_customer c USING (customer_email)
    JOIN dim_product  p USING (product_sku)
    ORDER BY r.order_id;
"""

#: name -> (query, description). All must return 0 rows/0 diff to pass.
VERIFICATION_QUERIES: dict[str, str] = {
    "fact_grain_preserved": """
        SELECT (SELECT COUNT(*) FROM fact_orders) - (SELECT COUNT(*) FROM raw_sales) AS diff
    """,
    "revenue_preserved_to_the_cent": """
        SELECT ROUND(
            (SELECT SUM(amount) FROM fact_orders)
          - (SELECT SUM(quantity * unit_price) FROM raw_sales), 2) AS diff
    """,
    "no_orphan_customer_keys": """
        SELECT COUNT(*) FROM fact_orders f
        LEFT JOIN dim_customer c USING (customer_key) WHERE c.customer_key IS NULL
    """,
    "no_orphan_product_keys": """
        SELECT COUNT(*) FROM fact_orders f
        LEFT JOIN dim_product p USING (product_key) WHERE p.product_key IS NULL
    """,
    "no_orphan_date_keys": """
        SELECT COUNT(*) FROM fact_orders f
        LEFT JOIN dim_date d USING (date_key) WHERE d.date_key IS NULL
    """,
}

EXPORT_ORDER = {
    "dim_customer": "customer_key",
    "dim_product": "product_key",
    "dim_date": "date_key",
    "fact_orders": "order_id",
}


def load_flat(con: duckdb.DuckDBPyConnection, csv_path: Path = SAMPLE_CSV) -> int:
    """Land the flat extract; return its row count (the grain baseline)."""
    con.execute(SQL_LOAD, [str(csv_path)])
    return con.execute("SELECT COUNT(*) FROM raw_sales").fetchone()[0]


def build_star(con: duckdb.DuckDBPyConnection) -> None:
    """Dimensions first (facts reference them), then the fact."""
    for sql in (SQL_DIM_CUSTOMER, SQL_DIM_PRODUCT, SQL_DIM_DATE, SQL_FACT):
        con.execute(sql)


def verify_star(con: duckdb.DuckDBPyConnection) -> dict[str, float]:
    """Run all lossless-refactor assertions; return {check: observed_value}."""
    return {
        name: (con.execute(sql).fetchone()[0] or 0) for name, sql in VERIFICATION_QUERIES.items()
    }


def export_star(con: duckdb.DuckDBPyConnection, outdir: Path) -> list[Path]:
    """Write each table as ordered CSV so output is byte-stable for tests."""
    outdir.mkdir(parents=True, exist_ok=True)
    written = []
    for table, order_col in EXPORT_ORDER.items():
        path = outdir / f"{table}.csv"
        con.execute(
            f"COPY (SELECT * FROM {table} ORDER BY {order_col}) TO '{path.as_posix()}' (HEADER)"
        )
        written.append(path)
    return written


def run(csv_path: Path = SAMPLE_CSV, outdir: Path | None = None) -> dict[str, float]:
    """Full lesson flow: load → build → verify → (optionally) export."""
    with duckdb.connect(":memory:") as con:
        load_flat(con, csv_path)
        build_star(con)
        checks = verify_star(con)
        if outdir is not None:
            export_star(con, outdir)
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=SAMPLE_CSV)
    parser.add_argument("--outdir", type=Path, default=Path(__file__).parent / "_workdir")
    args = parser.parse_args()

    checks = run(args.input, args.outdir)
    ok = all(v == 0 for v in checks.values())
    for name, value in checks.items():
        print(f"{'ok  ' if value == 0 else 'FAIL'} {name} (diff/orphans = {value})")
    print(f"star schema: {'VERIFIED LOSSLESS' if ok else 'BROKEN — see failures above'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
