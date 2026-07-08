"""A metrics layer from YAML: define every business number exactly once.

The disease this cures: five dashboards, five hand-written 'net revenue'
queries, three different answers in the Monday meeting. The cure: metric
DEFINITIONS live in metrics.yml (reviewable data), a compiler turns
(metric, dimensions) requests into SQL, and every consumer — CSV export,
JSON API, the HTML mini-dashboard — flows through the same definitions.

Compiler rules worth stealing:
* requested dimensions are validated against the metric's ALLOWED list —
  asking for net_revenue by 'channel' when finance defined it date×region
  is an error, not a silent new metric;
* ratio metrics (avg_order_value) are defined as SUM/SUM in one expr —
  the layer makes averaging averages structurally impossible;
* canonical filters (web_revenue) live in the definition, not in each
  consumer's WHERE clause.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb
import yaml

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_CSV = LESSON_DIR / "data" / "sample" / "gold_orders.csv"
METRICS_YML = LESSON_DIR / "data" / "sample" / "metrics.yml"


class UnknownMetricError(KeyError):
    pass


class DimensionNotAllowedError(ValueError):
    pass


def load_definitions(path: Path = METRICS_YML) -> dict:
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    spec["metrics_by_name"] = {m["name"]: m for m in spec["metrics"]}
    return spec


def compile_metric(spec: dict, metric: str, dimensions: list[str] | None = None) -> str:
    """(metric, dimensions) → one SQL statement, validated against the spec."""
    if metric not in spec["metrics_by_name"]:
        known = ", ".join(sorted(spec["metrics_by_name"]))
        raise UnknownMetricError(f"unknown metric {metric!r} — known: {known}")
    m = spec["metrics_by_name"][metric]
    dimensions = dimensions or []
    for d in dimensions:
        if d not in m["dimensions"]:
            raise DimensionNotAllowedError(
                f"dimension {d!r} not allowed for {metric!r} (allowed: {m['dimensions']})"
            )

    select = [*dimensions, f"{m['expr']} AS {metric}"]
    sql = f"SELECT {', '.join(select)} FROM {spec['table']}"
    if m.get("filter"):
        sql += f" WHERE {m['filter']}"
    if dimensions:
        sql += f" GROUP BY {', '.join(dimensions)} ORDER BY {', '.join(dimensions)}"
    return sql


def run_metric(
    metric: str,
    dimensions: list[str] | None = None,
    csv_path: Path = SAMPLE_CSV,
    spec_path: Path = METRICS_YML,
) -> list[tuple]:
    spec = load_definitions(spec_path)
    with duckdb.connect(":memory:") as con:
        con.execute(
            f"CREATE TABLE {spec['table']} AS "
            f"SELECT * FROM read_csv_auto('{csv_path.as_posix()}', header = true)"
        )
        return con.execute(compile_metric(spec, metric, dimensions)).fetchall()


def export_all(
    outdir: Path, csv_path: Path = SAMPLE_CSV, spec_path: Path = METRICS_YML
) -> dict[str, Path]:
    """Every metric at its coarsest grain → one CSV + one JSON summary."""
    spec = load_definitions(spec_path)
    outdir.mkdir(parents=True, exist_ok=True)
    summary: dict[str, float] = {}
    lines = ["metric,value"]
    for m in spec["metrics"]:
        value = run_metric(m["name"], None, csv_path, spec_path)[0][0]
        summary[m["name"]] = float(value)
        lines.append(f"{m['name']},{value}")
    csv_out = outdir / "metrics_summary.csv"
    csv_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    json_out = outdir / "metrics_summary.json"
    json_out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return {"csv": csv_out, "json": json_out}


def render_dashboard(
    outdir: Path, csv_path: Path = SAMPLE_CSV, spec_path: Path = METRICS_YML
) -> Path:
    """A dependency-free HTML scorecard — 'serving' can be a static file."""
    spec = load_definitions(spec_path)
    cards = []
    for m in spec["metrics"]:
        value = run_metric(m["name"], None, csv_path, spec_path)[0][0]
        cards.append(
            f'<div class="card"><div class="value">{value:,.2f}</div>'
            f'<div class="name">{m["name"]}</div>'
            f'<div class="desc">{m["description"]}</div></div>'
        )
    html = (
        "<!doctype html><meta charset='utf-8'><title>Metrics</title>"
        "<style>body{font-family:system-ui;background:#fafaf7;margin:2rem}"
        ".grid{display:flex;gap:1rem;flex-wrap:wrap}"
        ".card{background:#fff;border:1px solid #ddd;border-radius:10px;"
        "padding:1rem 1.4rem;min-width:200px}"
        ".value{font-size:1.7rem;font-weight:700}.name{color:#555;font-weight:600}"
        ".desc{color:#888;font-size:.85rem;margin-top:.3rem}</style>"
        f"<h1>Business Metrics</h1><div class='grid'>{''.join(cards)}</div>"
    )
    outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / "dashboard.html"
    out.write_text(html, encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metric", default="net_revenue")
    parser.add_argument("--by", nargs="*", default=["region"])
    parser.add_argument("--outdir", type=Path, default=Path(__file__).parent / "_workdir")
    args = parser.parse_args()

    for row in run_metric(args.metric, args.by):
        print(row)
    paths = export_all(args.outdir)
    dash = render_dashboard(args.outdir)
    print(f"exports: {paths['csv'].name}, {paths['json'].name}, {dash.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
