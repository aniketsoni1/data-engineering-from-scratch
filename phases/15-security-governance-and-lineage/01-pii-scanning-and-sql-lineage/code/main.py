"""PII scanning + SQL lineage: find sensitive data, then find where it flows.

Governance's two eternal questions, answered with code:

1. **"Where is the PII?"** — a column scanner combining value patterns
   (email/phone/IP regexes, Luhn-validated card numbers) with column-name
   heuristics, scored by match rate. Regex alone over-fires (any 16 digits);
   Luhn's checksum turns "looks like a card" into "IS a valid card shape".
2. **"Where does it FLOW?"** — a lineage extractor that parses CREATE TABLE
   ... AS statements for FROM/JOIN sources, builds the table-level DAG, and
   renders it as Mermaid. Combined output: which DOWNSTREAM tables inherit
   PII from tainted sources — the blast radius of a deletion request.
"""

from __future__ import annotations

import argparse
import csv
import re
from dataclasses import dataclass
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_CSV = LESSON_DIR / "data" / "sample" / "signups.csv"
SQL_DIR = LESSON_DIR / "data" / "sample" / "sql"

# --- PII detection ----------------------------------------------------------

PATTERNS: dict[str, re.Pattern] = {
    "email": re.compile(r"^[\w.+-]+@[\w-]+\.[\w.]+$"),
    "phone": re.compile(r"^\+?[\d\s().-]{7,20}$"),
    "ipv4": re.compile(r"^(\d{1,3}\.){3}\d{1,3}$"),
    "card_number": re.compile(r"^[\d\s-]{13,19}$"),
}

#: Column-name hints raise confidence even when values are ambiguous.
NAME_HINTS: dict[str, tuple[str, ...]] = {
    "email": ("email", "e_mail", "mail"),
    "phone": ("phone", "mobile", "tel"),
    "person_name": ("name", "full_name", "first_name", "last_name", "surname"),
    "ipv4": ("ip", "ip_address"),
    "card_number": ("card", "pan", "cc_number"),
}


def luhn_valid(number: str) -> bool:
    """Luhn checksum — the difference between '16 digits' and 'a real card shape'."""
    digits = [int(d) for d in re.sub(r"\D", "", number)]
    if len(digits) < 13:
        return False
    checksum = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0


@dataclass(frozen=True)
class PiiFinding:
    column: str
    kind: str
    match_rate: float  # fraction of non-empty values matching
    name_hint: bool  # column name also suggests this kind
    confidence: str  # "high" | "medium"


def scan_column(name: str, values: list[str]) -> list[PiiFinding]:
    """Scan one column: value patterns × name hints → scored findings."""
    non_empty = [v.strip() for v in values if v and v.strip()]
    findings: list[PiiFinding] = []
    if not non_empty:
        return findings

    lowered = name.lower()
    for kind, pattern in PATTERNS.items():
        matches = [v for v in non_empty if pattern.match(v)]
        if kind == "card_number":
            matches = [v for v in matches if luhn_valid(v)]
        rate = len(matches) / len(non_empty)
        hinted = any(h in lowered for h in NAME_HINTS.get(kind, ()))
        if rate >= 0.8:
            findings.append(
                PiiFinding(
                    name,
                    kind,
                    round(rate, 2),
                    hinted,
                    "high" if hinted or rate == 1.0 else "medium",
                )
            )

    # Person names have no reliable value pattern — the NAME is the signal.
    if any(h == lowered or lowered.endswith(h) for h in NAME_HINTS["person_name"]):
        findings.append(PiiFinding(name, "person_name", 1.0, True, "medium"))
    return findings


def scan_csv(csv_path: Path = SAMPLE_CSV) -> list[PiiFinding]:
    with csv_path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        columns: dict[str, list[str]] = {c: [] for c in reader.fieldnames or []}
        for row in reader:
            for c, v in row.items():
                columns[c].append(v or "")
    findings: list[PiiFinding] = []
    for name, values in columns.items():
        findings.extend(scan_column(name, values))
    return findings


# --- SQL lineage --------------------------------------------------------------

CREATE_RE = re.compile(r"CREATE\s+(?:OR\s+REPLACE\s+)?TABLE\s+(\w+)\s+AS", re.I)
SOURCE_RE = re.compile(r"\b(?:FROM|JOIN)\s+(\w+)", re.I)


def extract_lineage(sql_dir: Path = SQL_DIR) -> dict[str, set[str]]:
    """target table -> set of source tables, parsed from CREATE ... AS files."""
    edges: dict[str, set[str]] = {}
    for sql_file in sorted(sql_dir.glob("*.sql")):
        text = sql_file.read_text(encoding="utf-8")
        created = CREATE_RE.search(text)
        if not created:
            continue
        target = created.group(1)
        sources = {s for s in SOURCE_RE.findall(text) if s != target}
        edges[target] = sources
    return edges


def tainted_tables(edges: dict[str, set[str]], pii_sources: set[str]) -> set[str]:
    """Transitive closure: every table downstream of a PII-bearing source."""
    tainted = set(pii_sources)
    changed = True
    while changed:
        changed = False
        for target, sources in edges.items():
            if target not in tainted and sources & tainted:
                tainted.add(target)
                changed = True
    return tainted - pii_sources


def render_mermaid(edges: dict[str, set[str]], tainted: set[str]) -> str:
    """Lineage as a Mermaid graph; tainted tables get a red class."""
    lines = ["graph LR"]
    for target in sorted(edges):
        for source in sorted(edges[target]):
            lines.append(f"    {source} --> {target}")
    for t in sorted(tainted):
        lines.append(f"    class {t} tainted")
    lines.append("    classDef tainted fill:#f8d7da,stroke:#dc3545")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=SAMPLE_CSV)
    parser.add_argument("--sql", type=Path, default=SQL_DIR)
    args = parser.parse_args()

    findings = scan_csv(args.csv)
    print("== PII findings ==")
    for f in findings:
        print(
            f"  [{f.confidence:^6}] {f.column}: {f.kind} (match_rate={f.match_rate}, "
            f"name_hint={f.name_hint})"
        )

    edges = extract_lineage(args.sql)
    pii_source = {"raw_signups"}  # the scanned feed lands here
    downstream = tainted_tables(edges, pii_source)
    print("== lineage ==")
    print(render_mermaid(edges, downstream), end="")
    print(f"tables inheriting PII from {sorted(pii_source)}: {sorted(downstream)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
