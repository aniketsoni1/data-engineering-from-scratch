"""SCD Type 2: keep full attribute history with validity intervals.

dim rows carry (surrogate_key, natural_key, attrs..., valid_from,
valid_to, is_current). Applying a snapshot batch:

  changed rows  -> expire current version (valid_to = batch_date,
                   is_current = false) + insert new version
  new naturals  -> insert first version
  unchanged     -> untouched (that's what makes SCD2 cheap day-to-day)

Facts join on the surrogate key of the version valid AT EVENT TIME —
"as-of" truth, the entire reason SCD2 exists.
"""

from __future__ import annotations

import duckdb

DDL = """
    CREATE SEQUENCE IF NOT EXISTS seq_dim START 1;
    CREATE TABLE IF NOT EXISTS dim_customer (
        customer_key INT,
        customer_id  VARCHAR,
        tier         VARCHAR,
        city         VARCHAR,
        valid_from   DATE,
        valid_to     DATE,          -- 9999-12-31 = open version
        is_current   BOOLEAN
    );
"""
OPEN_END = "9999-12-31"


def apply_scd2(con: duckdb.DuckDBPyConnection, batch_date: str) -> dict[str, int]:
    """Apply the staged snapshot (stg_customers: customer_id, tier, city)."""
    expired = con.execute(
        """
        UPDATE dim_customer d
        SET valid_to = ?, is_current = FALSE
        FROM stg_customers s
        WHERE d.customer_id = s.customer_id AND d.is_current
          AND (d.tier <> s.tier OR d.city <> s.city)
    """,
        [batch_date],
    ).fetchone()[0]

    inserted = con.execute(
        f"""
        INSERT INTO dim_customer
        SELECT nextval('seq_dim'), s.customer_id, s.tier, s.city,
               CAST(? AS DATE), DATE '{OPEN_END}', TRUE
        FROM stg_customers s
        LEFT JOIN dim_customer d
          ON d.customer_id = s.customer_id AND d.is_current
        WHERE d.customer_id IS NULL
    """,
        [batch_date],
    ).fetchone()[0]

    return {"expired": int(expired), "inserted_versions": int(inserted)}


def as_of(con: duckdb.DuckDBPyConnection, customer_id: str, on_date: str) -> tuple:
    """The as-of lookup: which version was true on a given date?"""
    return con.execute(
        """
        SELECT tier, city FROM dim_customer
        WHERE customer_id = ? AND valid_from <= CAST(? AS DATE)
          AND valid_to > CAST(? AS DATE)
    """,
        [customer_id, on_date, on_date],
    ).fetchone()


def stage(con: duckdb.DuckDBPyConnection, rows: list[tuple[str, str, str]]) -> None:
    con.execute(
        "CREATE OR REPLACE TABLE stg_customers (customer_id VARCHAR, tier VARCHAR, city VARCHAR)"
    )
    con.executemany("INSERT INTO stg_customers VALUES (?, ?, ?)", rows)
