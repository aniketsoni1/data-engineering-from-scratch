"""Shared helpers for the repo automation scripts.

Every script in this directory is runnable both locally and inside GitHub
Actions, so nothing here may depend on the current working directory: all
paths are resolved from the location of this file.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

#: Repository root, resolved relative to this file (scripts/_lib.py).
REPO_ROOT: Path = Path(__file__).resolve().parents[1]
PHASES_DIR: Path = REPO_ROOT / "phases"

#: Directory names a lesson must contain, per the lesson contract (AGENTS.md).
REQUIRED_LESSON_FILES: tuple[str, ...] = (
    "docs/en.md",
    "code/main.py",
    "code/README.md",
    "code/tests/test_main.py",
    "quiz.json",
)
REQUIRED_LESSON_DIRS: tuple[str, ...] = ("data/sample", "data/expected", "outputs")

#: Frontmatter keys every docs/en.md must declare, with their expected types.
REQUIRED_FRONTMATTER: dict[str, type | tuple[type, ...]] = {
    "title": str,
    "phase": str,
    "lesson": str,
    "tags": list,
    "tools": list,
    "estimated_time_minutes": int,
    "difficulty": str,
    "artifact": str,
}
ALLOWED_DIFFICULTY: tuple[str, ...] = ("beginner", "intermediate", "advanced")

#: Section headings every lesson doc must contain, in order of appearance.
REQUIRED_DOC_SECTIONS: tuple[str, ...] = (
    "## The real-world problem",
    "## Build it",
    "## Use it",
    "## Production considerations",
)

_SLUG_RE = re.compile(r"^\d{2}-[a-z0-9]+(-[a-z0-9]+)*$")


@dataclass
class Lesson:
    """A lesson directory plus its parsed metadata."""

    phase_slug: str
    lesson_slug: str
    path: Path
    frontmatter: dict[str, Any] = field(default_factory=dict)

    @property
    def rel(self) -> str:
        return f"phases/{self.phase_slug}/{self.lesson_slug}"


def slug_ok(slug: str) -> bool:
    """True if a phase/lesson directory name matches ``NN-kebab-case``."""
    return bool(_SLUG_RE.match(slug))


def iter_phase_dirs() -> list[Path]:
    """All phase directories, sorted by their numeric prefix."""
    if not PHASES_DIR.is_dir():
        return []
    return sorted(p for p in PHASES_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))


def iter_lessons(with_frontmatter: bool = True) -> list[Lesson]:
    """Discover every lesson directory under ``phases/``.

    A directory counts as a lesson when it is a direct child of a phase
    directory. Frontmatter parse errors are surfaced as an empty dict so the
    audit script can report them precisely instead of crashing.
    """
    lessons: list[Lesson] = []
    for phase_dir in iter_phase_dirs():
        for lesson_dir in sorted(p for p in phase_dir.iterdir() if p.is_dir()):
            fm: dict[str, Any] = {}
            if with_frontmatter:
                doc = lesson_dir / "docs" / "en.md"
                if doc.is_file():
                    fm = parse_frontmatter(doc.read_text(encoding="utf-8")) or {}
            lessons.append(
                Lesson(
                    phase_slug=phase_dir.name,
                    lesson_slug=lesson_dir.name,
                    path=lesson_dir,
                    frontmatter=fm,
                )
            )
    return lessons


def parse_frontmatter(text: str) -> dict[str, Any] | None:
    """Parse a YAML frontmatter block (``--- ... ---``) at the top of a doc.

    Returns None when the document has no frontmatter or it fails to parse —
    callers decide whether that is an error.
    """
    if not text.startswith("---"):
        return None
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    try:
        data = yaml.safe_load(parts[1])
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def titleize(slug: str) -> str:
    """``05-batch-pipelines`` → ``Batch Pipelines`` (for generated docs)."""
    body = re.sub(r"^\d{2}-", "", slug)
    small = {"and", "or", "the", "of", "for", "a", "vs"}
    words = body.split("-")
    out = [w if w in small and i else w.capitalize() for i, w in enumerate(words)]
    return (
        " ".join(out)
        .replace("Dbt", "dbt")
        .replace("Duckdb", "DuckDB")
        .replace("Sql", "SQL")
        .replace("Api", "API")
        .replace("Cicd", "CI/CD")
        .replace("Pii", "PII")
        .replace("Slo", "SLO")
    )


def count_test_functions(test_file: Path) -> int:
    """Number of ``def test_*`` functions in a test module (text scan)."""
    if not test_file.is_file():
        return 0
    return len(re.findall(r"^def test_\w+", test_file.read_text(encoding="utf-8"), re.M))


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def dump_json(data: Any) -> str:
    """Deterministic JSON encoding (stable diffs, catalog --check)."""
    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=False) + "\n"
