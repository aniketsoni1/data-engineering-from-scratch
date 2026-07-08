#!/usr/bin/env python3
"""Run the urban-mobility-weather sample pipeline end-to-end.

Stages (classic medallion flow):

    bronze_ingest     raw trips CSV + weather JSON → partitioned bronze lake
    silver_transform  typed, deduplicated, conformed silver tables
    gold_marts        analytics marts (daily mobility x weather, station stats)
    quality report    declarative rules over silver + gold, Markdown + JSON

Offline by default: bundled fixtures make every run deterministic in CI.
``--live`` swaps the weather fixture for a real Open-Meteo API call
(free, no API key) — failures fall back to fixtures with a warning.

Usage:
    python scripts/run_sample_pipeline.py [--live] [--run-date YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
import time
from datetime import date
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_DIR = REPO_ROOT / "pipelines" / "urban-mobility-weather"
SRC_DIR = PIPELINE_DIR / "src"


def _load(name: str) -> ModuleType:
    """Import a pipeline module by file path (keeps repo import-safe)."""
    spec = importlib.util.spec_from_file_location(f"umw_{name}", SRC_DIR / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"umw_{name}"] = module  # allow intra-pipeline imports
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="fetch live weather from Open-Meteo")
    parser.add_argument(
        "--run-date",
        type=date.fromisoformat,
        default=None,
        help="logical run date (defaults to the fixture window end)",
    )
    args = parser.parse_args()

    if not SRC_DIR.is_dir():
        print(f"FAIL: pipeline source not found at {SRC_DIR}", file=sys.stderr)
        return 1

    utils = _load("utils")
    bronze = _load("bronze_ingest")
    silver = _load("silver_transform")
    gold = _load("gold_marts")
    quality = _load("quality_checks")

    config = utils.load_config()
    run_date = args.run_date or utils.default_run_date(config)

    print(f"pipeline : urban-mobility-weather (run_date={run_date}, live={args.live})")
    started = time.perf_counter()

    stages = (
        ("bronze", lambda: bronze.run(config, run_date=run_date, live=args.live)),
        ("silver", lambda: silver.run(config, run_date=run_date)),
        ("gold", lambda: gold.run(config, run_date=run_date)),
    )
    for name, fn in stages:
        t0 = time.perf_counter()
        metrics = fn()
        dt = time.perf_counter() - t0
        pretty = ", ".join(f"{k}={v}" for k, v in metrics.items())
        print(f"  {name:<7} ok in {dt:5.2f}s  ({pretty})")

    # Always finish with a quality report — a pipeline without one is a rumor.
    results = quality.run_all(config)
    md_path, json_path = quality.write_reports(config, results)
    failed_critical = [r for r in results if not r.passed and r.severity == "critical"]
    print(
        f"  quality {'ok' if not failed_critical else 'CRITICAL FAILURES'}: "
        f"{sum(r.passed for r in results)}/{len(results)} checks passed"
    )
    print(f"  reports : {md_path.relative_to(REPO_ROOT)}, {json_path.relative_to(REPO_ROOT)}")
    print(f"pipeline finished in {time.perf_counter() - started:.2f}s")

    return 1 if failed_critical else 0


if __name__ == "__main__":
    raise SystemExit(main())
