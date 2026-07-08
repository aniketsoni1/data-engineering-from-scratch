"""The five window-function patterns every data engineer ships weekly.

Each pattern is a named SQL constant + a thin runner. The SQL is the lesson;
Python only feeds DuckDB and returns rows. All queries read the same rides
CSV so you can focus on what changes: the OVER clause.

Patterns:
    1. dedup            QUALIFY ROW_NUMBER() — kill duplicates, keep one
    2. running_total    cumulative revenue per day
    3. moving_average   3-day trailing average (frame clause!)
    4. top_n_per_group  each rider's longest rides
    5. sessionize       gaps-and-islands: LAG + cumulative SUM
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

LESSON_DIR = Path(__file__).resolve().parents[1]
RIDES_CSV = LESSON_DIR / "data" / "sample" / "rides.csv"

# -- 1. Deduplication. The single most-used window idiom in industry. --------
SQL_DEDUP = """
    SELECT * FROM read_csv_auto('{src}', header = true)
    QUALIFY ROW_NUMBER() OVER (PARTITION BY ride_id ORDER BY started_at) = 1
    ORDER BY ride_id
"""

# -- 2. Running total: the frame is "start of partition up to me". -----------
SQL_RUNNING_TOTAL = """
    WITH daily AS (
        SELECT CAST(started_at AS DATE) AS ride_date, ROUND(SUM(fare), 2) AS revenue
        FROM ({dedup})
        GROUP BY 1
    )
    SELECT
        ride_date,
        revenue,
        ROUND(SUM(revenue) OVER (ORDER BY ride_date
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS cumulative_revenue
    FROM daily
    ORDER BY ride_date
"""

# -- 3. Moving average: an explicit 3-row trailing frame. ---------------------
SQL_MOVING_AVG = """
    WITH daily AS (
        SELECT CAST(started_at AS DATE) AS ride_date, ROUND(SUM(fare), 2) AS revenue
        FROM ({dedup})
        GROUP BY 1
    )
    SELECT
        ride_date,
        revenue,
        ROUND(AVG(revenue) OVER (ORDER BY ride_date
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS revenue_3d_avg
    FROM daily
    ORDER BY ride_date
"""

# -- 4. Top-N per group: rank inside each rider, keep the podium. -------------
SQL_TOP_N = """
    SELECT rider_id, ride_id, duration_min
    FROM ({dedup})
    QUALIFY ROW_NUMBER() OVER (PARTITION BY rider_id ORDER BY duration_min DESC, ride_id) <= {n}
    ORDER BY rider_id, duration_min DESC, ride_id
"""

# -- 5. Sessionization (gaps & islands): new session when the gap > threshold.
# LAG finds each rider's previous ride; a boolean "new session" flag is then
# cumulatively summed into a session number. Two windows, zero self-joins.
SQL_SESSIONS = """
    WITH ordered AS (
        SELECT rider_id, started_at,
               CASE WHEN started_at - LAG(started_at) OVER w <= INTERVAL '{gap_min} minutes'
                    THEN 0 ELSE 1 END AS is_new_session
        FROM ({dedup})
        WINDOW w AS (PARTITION BY rider_id ORDER BY started_at)
    )
    SELECT rider_id, started_at,
           SUM(is_new_session) OVER (PARTITION BY rider_id ORDER BY started_at) AS session_id
    FROM ordered
    ORDER BY rider_id, started_at
"""


def _con() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(":memory:")


def _dedup_sql(src: Path = RIDES_CSV) -> str:
    return SQL_DEDUP.format(src=src.as_posix())


def dedup(src: Path = RIDES_CSV) -> list[tuple]:
    with _con() as con:
        return con.execute(_dedup_sql(src)).fetchall()


def running_total(src: Path = RIDES_CSV) -> list[tuple]:
    with _con() as con:
        return con.execute(SQL_RUNNING_TOTAL.format(dedup=_dedup_sql(src))).fetchall()


def moving_average(src: Path = RIDES_CSV) -> list[tuple]:
    with _con() as con:
        return con.execute(SQL_MOVING_AVG.format(dedup=_dedup_sql(src))).fetchall()


def top_n_per_group(n: int = 2, src: Path = RIDES_CSV) -> list[tuple]:
    with _con() as con:
        return con.execute(SQL_TOP_N.format(dedup=_dedup_sql(src), n=n)).fetchall()


def sessionize(gap_min: int = 60, src: Path = RIDES_CSV) -> list[tuple]:
    with _con() as con:
        return con.execute(SQL_SESSIONS.format(dedup=_dedup_sql(src), gap_min=gap_min)).fetchall()


def export_expected(outdir: Path, src: Path = RIDES_CSV) -> None:
    """Write the running-total result as the lesson's committed contract."""
    outdir.mkdir(parents=True, exist_ok=True)
    with _con() as con:
        con.execute(
            f"COPY ({SQL_RUNNING_TOTAL.format(dedup=_dedup_sql(src))}) "
            f"TO '{(outdir / 'running_total.csv').as_posix()}' (HEADER)"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pattern", choices=["dedup", "running", "moving", "topn", "sessions"], default="sessions"
    )
    args = parser.parse_args()
    runner = {
        "dedup": dedup,
        "running": running_total,
        "moving": moving_average,
        "topn": top_n_per_group,
        "sessions": sessionize,
    }[args.pattern]
    for row in runner():
        print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
