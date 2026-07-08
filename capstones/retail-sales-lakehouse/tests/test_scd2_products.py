import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "cap_retail", Path(__file__).parents[1] / "src" / "scd2_products.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)


def test_as_of_join_uses_price_at_sale_time_not_current():
    con = m.demo_connection()
    rows = dict(
        (r[0], (float(r[4]), float(r[5]))) for r in con.execute(m.as_of_join_sql()).fetchall()
    )
    assert rows["r1"] == (10.00, 20.00)  # January sale at the January price
    assert rows["r2"] == (12.00, 12.00)  # February sale at the new price


def test_every_sale_resolves_exactly_one_version():
    con = m.demo_connection()
    n_sales = con.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
    n_joined = con.execute(f"SELECT COUNT(*) FROM ({m.as_of_join_sql()})").fetchone()[0]
    assert n_joined == n_sales  # no fan-out, no drops
