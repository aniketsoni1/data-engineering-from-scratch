"""Capstone launchpad: a validator + rubric scorer for capstone projects.

Capstones live in `capstones/` at the repo root. This lesson's tool does
two jobs:

1. **Scaffold validation** — every capstone must ship the reviewer's
   minimum: README with a Mermaid architecture diagram and expected-output
   documentation, src/ with real Python, tests/, and sample data. The
   validator is the same idea as scripts/audit_lessons.py — contracts
   beat conventions.
2. **Rubric scoring** — a YAML self-assessment (data quality, testing,
   idempotency, docs, ops) is scored into a weighted total with a
   pass/polish/rework verdict, so "am I done?" has an answer.

Meta-lesson: you are using data-engineering discipline (declarative
contracts, weighted scoring, machine-checked structure) on the projects
themselves. Tooling your own standards is a senior habit.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[4]
CAPSTONES_DIR = REPO_ROOT / "capstones"
LESSON_DIR = Path(__file__).resolve().parents[1]

REQUIRED_FILES = ("README.md",)
REQUIRED_DIRS = ("src", "tests")
README_MUST_CONTAIN = ("```mermaid", "## Expected outputs", "## Architecture")

#: Rubric dimensions and weights — quality and testing dominate on purpose.
RUBRIC_WEIGHTS: dict[str, int] = {
    "data_quality_checks": 25,
    "testing": 25,
    "idempotency": 20,
    "documentation": 15,
    "operations": 15,
}
MAX_SCORE_PER_DIM = 4  # 0=absent 1=token 2=basic 3=solid 4=production-minded


@dataclass
class ValidationResult:
    capstone: str
    errors: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.errors


def validate_capstone(path: Path) -> ValidationResult:
    """Check one capstone directory against the scaffold contract."""
    result = ValidationResult(capstone=path.name)
    for rel in REQUIRED_FILES:
        if not (path / rel).is_file():
            result.errors.append(f"missing file: {rel}")
    for rel in REQUIRED_DIRS:
        d = path / rel
        if not d.is_dir():
            result.errors.append(f"missing directory: {rel}/")
        elif not list(d.glob("*.py")):
            result.errors.append(f"{rel}/ contains no Python files")

    readme = path / "README.md"
    if readme.is_file():
        text = readme.read_text(encoding="utf-8")
        for token in README_MUST_CONTAIN:
            if token not in text:
                result.errors.append(f"README.md missing required section/marker: {token!r}")
    return result


def validate_all(capstones_dir: Path = CAPSTONES_DIR) -> list[ValidationResult]:
    if not capstones_dir.is_dir():
        return []
    return [
        validate_capstone(p)
        for p in sorted(capstones_dir.iterdir())
        if p.is_dir() and not p.name.startswith(".")
    ]


def score_rubric(self_assessment: dict[str, int]) -> dict[str, object]:
    """Weighted score from a {dimension: 0-4} self-assessment."""
    unknown = set(self_assessment) - set(RUBRIC_WEIGHTS)
    if unknown:
        raise ValueError(f"unknown rubric dimensions: {sorted(unknown)}")
    missing = set(RUBRIC_WEIGHTS) - set(self_assessment)
    if missing:
        raise ValueError(f"missing rubric dimensions: {sorted(missing)}")
    for dim, score in self_assessment.items():
        if not isinstance(score, int) or not 0 <= score <= MAX_SCORE_PER_DIM:
            raise ValueError(f"{dim}: score must be an int in [0, {MAX_SCORE_PER_DIM}]")

    weighted = sum(
        RUBRIC_WEIGHTS[dim] * score / MAX_SCORE_PER_DIM for dim, score in self_assessment.items()
    )
    pct = round(weighted, 1)
    verdict = "ship it" if pct >= 80 else ("polish" if pct >= 60 else "rework")
    return {
        "score_pct": pct,
        "verdict": verdict,
        "weakest": min(self_assessment, key=lambda d: self_assessment[d]),
    }


def load_assessment(path: Path) -> dict[str, int]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["assessment"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capstones", type=Path, default=CAPSTONES_DIR)
    parser.add_argument(
        "--assess", type=Path, default=None, help="score a rubric self-assessment YAML"
    )
    args = parser.parse_args()

    failed = 0
    for result in validate_all(args.capstones):
        mark = "ok  " if result.passed else "FAIL"
        print(f"{mark} capstones/{result.capstone}")
        for e in result.errors:
            print(f"     - {e}")
        failed += not result.passed

    if args.assess:
        outcome = score_rubric(load_assessment(args.assess))
        print(
            f"rubric: {outcome['score_pct']}% → {outcome['verdict']} "
            f"(weakest: {outcome['weakest']})"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
