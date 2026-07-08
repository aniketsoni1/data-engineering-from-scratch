"""Validator + rubric tests against synthetic capstones (and the real dir)."""

import importlib.util
import sys
from pathlib import Path

import pytest

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_19_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

DATA = Path(__file__).resolve().parents[2] / "data"

GOOD_README = """# Demo Capstone

## Architecture

```mermaid
graph LR
  a --> b
```

## Expected outputs

A gold table and a quality report.
"""


def make_capstone(
    root: Path,
    name: str,
    *,
    readme: str = GOOD_README,
    with_src: bool = True,
    with_tests: bool = True,
) -> Path:
    c = root / name
    (c / "src").mkdir(parents=True)
    (c / "tests").mkdir(parents=True)
    (c / "README.md").write_text(readme, encoding="utf-8")
    if with_src:
        (c / "src" / "pipeline.py").write_text("x = 1\n", encoding="utf-8")
    if with_tests:
        (c / "tests" / "test_pipeline.py").write_text("def test_x(): pass\n", encoding="utf-8")
    return c


def test_complete_capstone_validates_clean(tmp_path):
    make_capstone(tmp_path, "retail-lakehouse")
    results = main.validate_all(tmp_path)
    assert len(results) == 1 and results[0].passed


def test_missing_mermaid_and_sections_are_named_precisely(tmp_path):
    make_capstone(tmp_path, "no-diagram", readme="# Bare\n\nwords only\n")
    (errors,) = [r.errors for r in main.validate_all(tmp_path)]
    assert any("```mermaid" in e for e in errors)
    assert any("## Expected outputs" in e for e in errors)
    assert any("## Architecture" in e for e in errors)


def test_empty_src_dir_fails_the_contract(tmp_path):
    make_capstone(tmp_path, "hollow", with_src=False)
    (result,) = main.validate_all(tmp_path)
    assert any("src/ contains no Python files" in e for e in result.errors)


def test_rubric_scores_weighted_and_verdicts():
    outcome = main.score_rubric(
        {
            "data_quality_checks": 3,
            "testing": 3,
            "idempotency": 4,
            "documentation": 2,
            "operations": 2,
        }
    )
    # 25*.75 + 25*.75 + 20*1 + 15*.5 + 15*.5 = 72.5 → polish
    assert outcome["score_pct"] == 72.5
    assert outcome["verdict"] == "polish"
    assert outcome["weakest"] in ("documentation", "operations")


def test_rubric_rejects_unknown_missing_and_out_of_range():
    with pytest.raises(ValueError, match="unknown rubric"):
        main.score_rubric({**{d: 2 for d in main.RUBRIC_WEIGHTS}, "vibes": 4})
    with pytest.raises(ValueError, match="missing rubric"):
        main.score_rubric({"testing": 3})
    bad = {d: 2 for d in main.RUBRIC_WEIGHTS}
    bad["testing"] = 9
    with pytest.raises(ValueError, match="in \\[0, 4\\]"):
        main.score_rubric(bad)


def test_example_assessment_file_loads_and_scores():
    assessment = main.load_assessment(DATA / "sample" / "example_assessment.yml")
    outcome = main.score_rubric(assessment)
    assert outcome["score_pct"] == 72.5


def test_the_real_capstones_directory_passes_the_validator():
    """Integration: the five shipped capstones must satisfy their own contract."""
    results = main.validate_all()
    assert len(results) >= 5, "expected at least 5 capstones in capstones/"
    for r in results:
        assert r.passed, f"capstones/{r.capstone}: {r.errors}"
