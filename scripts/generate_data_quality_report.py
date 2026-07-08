#!/usr/bin/env python3
"""Run the declarative data-quality framework and publish reports.

Executes every rule in ``pipelines/urban-mobility-weather/config/quality_rules.yml``
against the local lake and writes:

    pipelines/urban-mobility-weather/reports/data_quality_report.md
    pipelines/urban-mobility-weather/reports/data_quality_report.json

If the lake has not been built yet, the sample pipeline is run first (offline)
so this script always works on a fresh clone and in CI.

Exit codes:
    0  all checks passed, or only WARN-severity failures without --strict-warn
    1  any CRITICAL check failed and --strict was given

Usage:
    python scripts/generate_data_quality_report.py [--strict]
"""

from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_DIR = REPO_ROOT / "pipelines" / "urban-mobility-weather"
SRC_DIR = PIPELINE_DIR / "src"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"umw_{name}", SRC_DIR / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"umw_{name}"] = module
    spec.loader.exec_module(module)
    return module


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="exit 1 if any CRITICAL rule fails")
    args = parser.parse_args()

    utils = _load("utils")
    config = utils.load_config()

    # Self-healing for fresh clones: build the lake if gold is missing.
    gold_dir = PIPELINE_DIR / config["paths"]["gold"]
    has_outputs = gold_dir.is_dir() and any(
        f for f in gold_dir.rglob("*") if f.is_file() and f.name != ".gitkeep"
    )
    if not has_outputs:
        print("lake is empty — running the sample pipeline (offline) first ...")
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "run_sample_pipeline.py")],
            check=True,
        )

    quality = _load("quality_checks")
    results = quality.run_all(config)
    md_path, json_path = quality.write_reports(config, results)

    passed = sum(r.passed for r in results)
    critical_failures = [r for r in results if not r.passed and r.severity == "critical"]
    warn_failures = [r for r in results if not r.passed and r.severity == "warn"]

    print(f"quality: {passed}/{len(results)} checks passed")
    for r in critical_failures:
        print(f"  CRITICAL  {r.dataset}: {r.name} — {r.details}", file=sys.stderr)
    for r in warn_failures:
        print(f"  warn      {r.dataset}: {r.name} — {r.details}")
    print(f"reports: {md_path.relative_to(REPO_ROOT)}, {json_path.relative_to(REPO_ROOT)}")

    if critical_failures and args.strict:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
