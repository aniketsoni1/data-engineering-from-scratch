"""Starter core: SCD2 product dimension + the as-of join.

This is the piece to get right FIRST: revenue attribution is wrong the
moment sales join to today's price instead of the price at sale time.
Extend into the full lakehouse per the README milestones.
"""

from __future__ import annotations

import duckdb

DDL = """
    CREATE TABLE IF NOT EXISTS dim_product (
        product_key INT, sku VARCHAR, price DECIMAL(10,2),
        valid_from DATE, valid_to DATE, is_current BOOLEAN
    );
"""


def as_of_join_sql() -> str:
    """Sales × product-version valid AT SALE TIME (not today's version)."""
    return """
        SELECT s.receipt_id, s.sku, s.qty, s.sale_date,
               p.price               AS price_at_sale,
               s.qty * p.price       AS revenue
        FROM sales s
        JOIN dim_product p
          ON p.sku = s.sku
         AND p.valid_from <= s.sale_date
         AND p.valid_to   >  s.sale_date
    """


def demo_connection() -> duckdb.DuckDBPyConnection:
    """Tiny worked example: one SKU, price change mid-window."""
    con = duckdb.connect(":memory:")
    con.execute(DDL)
    con.execute("""
        INSERT INTO dim_product VALUES
          (1, 'SKU-1', 10.00, DATE '2026-01-01', DATE '2026-02-01', FALSE),
          (2, 'SKU-1', 12.00, DATE '2026-02-01', DATE '9999-12-31', TRUE);
        CREATE TABLE sales (receipt_id VARCHAR, sku VARCHAR, qty INT, sale_date DATE);
        INSERT INTO sales VALUES
          ('r1', 'SKU-1', 2, DATE '2026-01-15'),
          ('r2', 'SKU-1', 1, DATE '2026-02-15');
    """)
    return con
