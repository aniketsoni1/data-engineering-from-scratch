---
title: PII Scanning & SQL Lineage
phase: 15-security-governance-and-lineage
lesson: 01-pii-scanning-and-sql-lineage
tags: [pii, governance, lineage, gdpr, security, mermaid]
tools: [python, sql]
estimated_time_minutes: 120
difficulty: advanced
artifact: outputs/artifact.md
---

# PII Scanning & SQL Lineage

A deletion request arrives: *"remove everything about jane@example.com, you have 30
days."* Two questions decide whether that's an afternoon or a crisis: **where is the
personal data?** and **where has it flowed?** Most teams can answer neither with
evidence. This lesson builds both answers as code: a PII scanner with real precision
mechanics, and a lineage extractor that turns your SQL into a taint-propagation graph.

## The real-world problem

The signups feed was "just operational data" — until marketing built an export on top
of it, which analytics joined into three marts, one of which lands in a partner
S3 bucket nightly. Nobody documented any of this; it's all in the SQL, where
documentation goes to be true. When legal asks for the PII inventory, grepping for
`email` finds 340 columns (most of them `email_opt_out` booleans), and the one that
matters — `contact` in a table named `misc_v2` — isn't among them. Value-based
scanning plus lineage is how you answer with evidence instead of vibes.

## Concepts

- **Detection = patterns × names × validation.** A regex finds *shapes* (emails, IPs,
  phones); column-name hints (`email`, `full_name`) add intent; and for card numbers,
  the **Luhn checksum** turns "any 16 digits" into "a valid card shape" — the test
  suite proves random digits in a column *named* `card_number` do **not** fire.
  Precision is the product: a scanner that cries wolf gets muted (same social failure
  mode as noisy quality rules in phase 10).
- **Match-rate scoring**: a column where 100% of values are emails is a different
  finding from one where 3% are. Thresholds (≥ 0.8 here) plus confidence tiers make
  results triageable.
- **Person names have no value pattern** — `full_name`-style column names *are* the
  signal, at medium confidence, for a human to confirm. Honest scanners say "medium".
- **Lineage from SQL**: `CREATE TABLE x AS SELECT … FROM a JOIN b` *is* an edge list.
  Two regexes recover the table-level DAG from the code that already exists — no
  metadata platform purchase required.
- **Taint propagation**: transitive closure from PII-bearing sources marks every
  downstream table. That set *is* the deletion request's blast radius, and the
  Mermaid rendering is the picture you paste into the compliance ticket.

## Build it

`code/main.py`: `luhn_valid`, `scan_column` (patterns × hints × rates), `scan_csv`,
then `extract_lineage` (two regexes over `data/sample/sql/`), `tainted_tables`
(fixpoint closure), `render_mermaid`.

```bash
cd phases/15-security-governance-and-lineage/01-pii-scanning-and-sql-lineage/code
python main.py
```

## Use it

The scan flags exactly five columns (email, phone, IP, card, name) and — as important —
does *not* flag `plan`, `notes`, or `user_id`. The lineage run shows `raw_signups`
tainting all three downstream tables, including `mart_plan_counts`, which contains no
PII columns itself but is *derived from* PII-bearing data — a distinction auditors care
about and grep never sees. Contract: `data/expected/lineage.mermaid`.

## Production considerations

- **Scan at ingestion, not annually.** Wire the scanner into bronze landing (phase 06):
  new columns get scanned the day they appear, and findings become quality-style
  warnings (phase 10's engine can host them).
- **Column-level lineage** is the upgrade path: parse SELECT lists (with a real SQL
  parser like sqlglot) to track *which columns* flow, not just which tables touch.
  Table-level is the honest 80% you can build today.
- **Minimize first, govern second**: the strongest PII control is not collecting it.
  `mart_marketing_export` carrying `full_name` + `email` should trigger a "does
  marketing actually need this?" conversation, not just a tag.
- **False negatives are the scary quadrant**: free-text `notes` columns can hide
  anything. Pair pattern scanning with sampling reviews for text blobs.
- **Deletion mechanics**: with lineage in hand, deletion = delete at sources + rebuild
  downstream (medallion's rebuildability, phase 06, is suddenly a compliance feature).

## The artifact

`outputs/artifact.md` — the **PII Response Runbook**: inventory procedure, the
deletion-request checklist with SLA math, and the scanner/lineage patterns as
copy-paste code.

## Further reading

- sqlglot (production-grade SQL parsing for real lineage)
- GDPR Art. 17 / CCPA deletion obligations (the "why" behind the 30 days)
