"""Warehouse loading discipline: dimension upserts + idempotent fact loads.

A persistent DuckDB file plays the warehouse. Daily batches flow through:

    staging (this batch only)
      → dim_customer upsert   (SCD1: new naturals INSERT, changed attrs UPDATE,
                               surrogate keys NEVER change)
      → dim_product           (reference load + the UNKNOWN member, key -1)
      → fact_orders load      (delete-then-insert by batch key = rerun-safe;
                               unresolvable SKUs point at UNKNOWN, never dropped)

Every rule here exists because a 2 a.m. rerun once violated it somewhere.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE = LESSON_DIR / "data" / "sample"

DDL = """
    CREATE SEQUENCE IF NOT EXISTS seq_customer_key START 1;
    CREATE TABLE IF NOT EXISTS dim_customer (
        customer_key   INTEGER PRIMARY KEY,
        customer_email VARCHAR UNIQUE NOT NULL,
        customer_name  VARCHAR NOT NULL,
        customer_tier  VARCHAR NOT NULL
    );
    CREATE TABLE IF NOT EXISTS dim_product (
        product_key  INTEGER PRIMARY KEY,
        product_sku  VARCHAR UNIQUE NOT NULL,
        product_name VARCHAR NOT NULL,
        category     VARCHAR NOT NULL
    );
    CREATE TABLE IF NOT EXISTS fact_orders (
        order_id     INTEGER NOT NULL,
        customer_key INTEGER NOT NULL,
        product_key  INTEGER NOT NULL,
        order_date   DATE    NOT NULL,
        quantity     INTEGER NOT NULL,
        amount       DECIMAL(12,2) NOT NULL
    );
"""

#: Row -1 is the UNKNOWN member: facts with unresolvable dimensions attach
#: here instead of being dropped (losing revenue) or blocking the load.
UNKNOWN_PRODUCT = (-1, "UNKNOWN", "Unknown Product", "unknown")


def connect(db_path: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(db_path))
    con.execute(DDL)
    con.execute(
        "INSERT INTO dim_product SELECT ?, ?, ?, ? WHERE NOT EXISTS "
        "(SELECT 1 FROM dim_product WHERE product_key = -1)",
        list(UNKNOWN_PRODUCT),
    )
    return con


def load_products(con: duckdb.DuckDBPyConnection, csv_path: Path) -> int:
    """Reference dimension load: insert unseen SKUs with fresh surrogate keys."""
    con.execute(
        """
        INSERT INTO dim_product
        SELECT (SELECT COALESCE(MAX(product_key), 0) FROM dim_product WHERE product_key > 0)
               + ROW_NUMBER() OVER (ORDER BY s.product_sku),
               s.product_sku, s.product_name, s.category
        FROM read_csv_auto(?, header = true) s
        LEFT JOIN dim_product d USING (product_sku)
        WHERE d.product_sku IS NULL
        """,
        [str(csv_path)],
    )
    return con.execute("SELECT COUNT(*) FROM dim_product WHERE product_key > 0").fetchone()[0]


def stage_batch(con: duckdb.DuckDBPyConnection, csv_path: Path) -> int:
    con.execute(
        "CREATE OR REPLACE TABLE stg_orders AS SELECT * FROM read_csv_auto(?, header = true)",
        [str(csv_path)],
    )
    return con.execute("SELECT COUNT(*) FROM stg_orders").fetchone()[0]


def upsert_dim_customer(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """SCD1 upsert: UPDATE changed attributes in place, INSERT new naturals.

    The surrogate key is untouched by updates — history in the fact table
    keeps pointing at the same customer_key forever.
    """
    updated = con.execute(
        """
        UPDATE dim_customer d
        SET customer_name = s.customer_name, customer_tier = s.customer_tier
        FROM (SELECT DISTINCT customer_email, customer_name, customer_tier FROM stg_orders) s
        WHERE d.customer_email = s.customer_email
          AND (d.customer_name <> s.customer_name OR d.customer_tier <> s.customer_tier)
        """
    ).fetchone()[0]

    inserted = con.execute(
        """
        INSERT INTO dim_customer
        SELECT nextval('seq_customer_key'), s.customer_email, s.customer_name, s.customer_tier
        FROM (SELECT DISTINCT customer_email, customer_name, customer_tier FROM stg_orders) s
        LEFT JOIN dim_customer d USING (customer_email)
        WHERE d.customer_email IS NULL
        """
    ).fetchone()[0]
    return {"updated": int(updated), "inserted": int(inserted)}


def load_fact(con: duckdb.DuckDBPyConnection, batch_date: str) -> dict[str, int]:
    """Idempotent fact load: DELETE this batch's slice, then INSERT it fresh.

    Rerunning the same batch date is therefore safe — the second run
    replaces its own rows instead of doubling them.
    """
    con.execute("DELETE FROM fact_orders WHERE order_date = ?", [batch_date])
    con.execute(
        """
        INSERT INTO fact_orders
        SELECT
            s.order_id,
            c.customer_key,
            COALESCE(p.product_key, -1)          AS product_key,   -- UNKNOWN member
            s.order_date,
            s.quantity,
            ROUND(s.quantity * s.unit_price, 2)  AS amount
        FROM stg_orders s
        JOIN dim_customer c USING (customer_email)
        LEFT JOIN dim_product p USING (product_sku)
        WHERE s.order_date = ?
        """,
        [batch_date],
    )
    row = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(CASE WHEN product_key = -1 THEN 1 END), 0) "
        "FROM fact_orders WHERE order_date = ?",
        [batch_date],
    ).fetchone()
    return {"fact_rows": int(row[0]), "unknown_products": int(row[1])}


def run_batch(db_path: Path, orders_csv: Path, batch_date: str) -> dict[str, int]:
    """One warehouse load cycle for one batch date."""
    with connect(db_path) as con:
        load_products(con, SAMPLE / "products.csv")
        staged = stage_batch(con, orders_csv)
        dim_stats = upsert_dim_customer(con)
        fact_stats = load_fact(con, batch_date)
    return {"staged": staged, **dim_stats, **fact_stats}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path(__file__).parent / "_workdir" / "wh.duckdb")
    args = parser.parse_args()
    args.db.parent.mkdir(parents=True, exist_ok=True)
    for csv_file, batch_date in (
        ("day1_orders.csv", "2026-05-01"),
        ("day2_orders.csv", "2026-05-02"),
    ):
        stats = run_batch(args.db, SAMPLE / csv_file, batch_date)
        print(f"{batch_date}: {stats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
