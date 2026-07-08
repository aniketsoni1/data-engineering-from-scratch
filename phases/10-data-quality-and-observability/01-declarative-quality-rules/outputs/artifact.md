# Artifact — Quality Rulebook Starter

## Adoption order (do not skip ahead)
1. **Keys**: `unique` + `not_null` on every primary key of every published table
2. **Money/measures**: `not_null` on every column finance reads
3. **Enums**: `accepted_values` on every status/category (warn first, critical when stable)
4. **Freshness**: on every table with an SLA
5. **Volume**: `row_count_between` with generous bounds, tightened over a month
6. **Structure**: `schema` on every external feed (critical from day one)
7. **Joins**: `referential_integrity` on every FK a mart depends on
8. **Dups**: `no_duplicate_rows` on feeds with at-least-once delivery

## YAML palette (copy-paste)
```yaml
datasets:
  - name: <table>
    path: <file-or-glob>
    checks:
      - {type: not_null, columns: [id, amount], severity: critical}
      - {type: unique, column: id, severity: critical}
      - {type: accepted_values, column: status, values: [a, b], severity: warn}
      - {type: row_count_between, min: 100, max: 10000000, severity: critical}
      - {type: freshness, column: updated_at, max_age_days: 2, severity: critical}
      - {type: no_duplicate_rows, severity: warn}
      - {type: schema, columns: [id, status, amount, updated_at], severity: critical}
      - {type: referential_integrity, column: fk, ref_dataset: parent,
         ref_column: pk, severity: critical}
```

## Severity policy
| Severity | Meaning | Consequence |
|---|---|---|
| critical | data is wrong or structurally broken | pipeline stops; page/alert; downstream loads blocked |
| warn | data is suspicious or drifting | reported; reviewed in daily triage; promoted to critical if recurring |

Promotion rule: any warn that fires 3 runs in a row is either fixed or promoted. No permanent warnings.

## Engine invariants (test these in YOUR implementation)
- A check that errors reports as FAILED — the engine never crashes on bad data
- `as_of` is injected, never read from the wall clock inside checks
- Reports are dual: Markdown for humans, JSON (with a stable schema) for machines
- Exit code reflects ONLY critical failures, and only under `--strict`
