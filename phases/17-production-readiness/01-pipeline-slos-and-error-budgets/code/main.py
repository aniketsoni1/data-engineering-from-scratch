"""Pipeline SLOs and error budgets: measure reliability like SRE does.

'Is the pipeline healthy?' becomes answerable arithmetic over the run
ledger (every lesson since phase 05 has been writing one):

* freshness       — hours since last SUCCESSFUL run vs the SLO
* success rate    — successes / runs in the window vs the SLO
* duration p95    — tail latency vs the SLO (means hide the pain)
* error budget    — (1 - min_success_rate) is the allowed failure budget;
                    burn = failures_used / budget. >100% = budget blown.

Rollup per pipeline: healthy / at-risk (any budget >= 70% burned or one
soft breach) / breached (freshness broken or budget blown). The output is
a status page — the artifact your stakeholders actually wanted all along.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml

LESSON_DIR = Path(__file__).resolve().parents[1]
HISTORY = LESSON_DIR / "data" / "sample" / "run_history.ndjson"
SLO_CONFIG = LESSON_DIR / "data" / "sample" / "slo_config.yml"


@dataclass(frozen=True)
class PipelineHealth:
    pipeline: str
    freshness_hours: float | None  # None = never succeeded
    freshness_ok: bool
    success_rate: float
    success_rate_ok: bool
    duration_p95_min: float
    duration_ok: bool
    budget_burn_pct: float  # 100 = budget exactly spent
    status: str  # healthy | at-risk | breached


def _parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def load_runs(path: Path = HISTORY) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def percentile(values: list[float], pct: float) -> float:
    """Nearest-rank percentile — simple, deterministic, defensible."""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[rank - 1]


def evaluate_pipeline(name: str, runs: list[dict], slo: dict, as_of: datetime) -> PipelineHealth:
    mine = [r for r in runs if r["pipeline"] == name]
    successes = [r for r in mine if r["status"] == "success"]

    # -- freshness: age of the newest SUCCESS (failures don't refresh data!)
    if successes:
        last_ok = max(_parse_ts(r["finished"]) for r in successes)
        freshness = (as_of - last_ok).total_seconds() / 3600
    else:
        freshness = None
    freshness_ok = freshness is not None and freshness <= slo["freshness_hours"]

    # -- success rate over the window
    rate = len(successes) / len(mine) if mine else 0.0
    rate_ok = rate >= slo["min_success_rate"]

    # -- duration p95 over successful runs (failed runs measure failure, not work)
    durations = [
        (_parse_ts(r["finished"]) - _parse_ts(r["started"])).total_seconds() / 60 for r in successes
    ]
    p95 = round(percentile(durations, 95), 2)
    duration_ok = p95 <= slo["max_duration_minutes"]

    # -- error budget: allowed failure fraction; burn = used / allowed
    budget = 1.0 - slo["min_success_rate"]
    failure_rate = 1.0 - rate
    burn = round((failure_rate / budget) * 100, 1) if budget > 0 else float("inf")

    if not freshness_ok or burn > 100:
        status = "breached"
    elif burn >= 70 or not duration_ok or not rate_ok:
        status = "at-risk"
    else:
        status = "healthy"

    return PipelineHealth(
        pipeline=name,
        freshness_hours=None if freshness is None else round(freshness, 1),
        freshness_ok=freshness_ok,
        success_rate=round(rate, 3),
        success_rate_ok=rate_ok,
        duration_p95_min=p95,
        duration_ok=duration_ok,
        budget_burn_pct=burn,
        status=status,
    )


def evaluate_all(history: Path = HISTORY, config: Path = SLO_CONFIG) -> list[PipelineHealth]:
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    as_of = _parse_ts(cfg["as_of"])
    runs = load_runs(history)
    return [
        evaluate_pipeline(name, runs, slo, as_of) for name, slo in sorted(cfg["pipelines"].items())
    ]


def render_status_page(healths: list[PipelineHealth], as_of: str) -> str:
    icon = {"healthy": "🟢", "at-risk": "🟡", "breached": "🔴"}
    lines = [
        "# Pipeline Status",
        "",
        f"*As of {as_of}*",
        "",
        "| | Pipeline | Freshness (h) | Success rate | p95 (min) | Budget burn | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for h in healths:
        fresh = "never" if h.freshness_hours is None else f"{h.freshness_hours}"
        lines.append(
            f"| {icon[h.status]} | {h.pipeline} | {fresh} | {h.success_rate:.0%} "
            f"| {h.duration_p95_min} | {h.budget_burn_pct}% | **{h.status}** |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, default=HISTORY)
    parser.add_argument("--config", type=Path, default=SLO_CONFIG)
    args = parser.parse_args()

    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    healths = evaluate_all(args.history, args.config)
    print(render_status_page(healths, cfg["as_of"]), end="")
    return 0 if all(h.status != "breached" for h in healths) else 1


if __name__ == "__main__":
    raise SystemExit(main())
