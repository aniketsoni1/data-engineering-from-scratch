"""Deduplication as POLICY, not accident: three named strategies.

DISTINCT keeps an arbitrary row. Production dedup states which duplicate
survives and why:

    first_wins   — replays/retransmissions: the original is the truth
    latest_wins  — corrections: the newest version is the truth
    most_complete— merged sources: the row with fewest NULLs is the truth
"""

from __future__ import annotations

import duckdb

STRATEGIES = {
    "first_wins": "ORDER BY updated_at ASC, source_file ASC",
    "latest_wins": "ORDER BY updated_at DESC, source_file DESC",
    "most_complete": (
        "ORDER BY (CASE WHEN email IS NULL THEN 1 ELSE 0 END) +"
        " (CASE WHEN phone IS NULL THEN 1 ELSE 0 END) ASC, updated_at DESC"
    ),
}


def dedup(con: duckdb.DuckDBPyConnection, strategy: str) -> list[tuple]:
    """Return one survivor per business key according to the named policy."""
    if strategy not in STRATEGIES:
        raise ValueError(f"unknown dedup strategy {strategy!r}; pick from {sorted(STRATEGIES)}")
    return con.execute(f"""
        SELECT customer_id, email, phone, updated_at, source_file
        FROM contacts
        QUALIFY ROW_NUMBER() OVER (PARTITION BY customer_id {STRATEGIES[strategy]}) = 1
        ORDER BY customer_id
    """).fetchall()


def duplicate_report(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    """Always REPORT what was collapsed — silent dedup hides producer bugs."""
    return con.execute("""
        SELECT customer_id, COUNT(*) AS copies
        FROM contacts GROUP BY customer_id HAVING COUNT(*) > 1 ORDER BY copies DESC, customer_id
    """).fetchall()


def setup_demo(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("""
        CREATE TABLE contacts (customer_id VARCHAR, email VARCHAR, phone VARCHAR,
                               updated_at TIMESTAMP, source_file VARCHAR);
        INSERT INTO contacts VALUES
        ('c1', 'ada@a.com', NULL,        '2026-01-01 08:00', 'crm.csv'),
        ('c1', 'ada@a.com', '555-0101',  '2026-01-02 09:00', 'app.csv'),
        ('c1', NULL,        '555-0101',  '2026-01-03 10:00', 'web.csv'),
        ('c2', 'g@h.com',   '555-0202',  '2026-01-01 12:00', 'crm.csv'),
        ('c2', 'g@h.com',   '555-0202',  '2026-01-01 12:00', 'crm_replay.csv');
    """)
