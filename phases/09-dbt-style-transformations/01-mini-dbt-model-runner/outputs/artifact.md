# Artifact — SQL Model Project Template

## Layout (works for dbt, SQLMesh, or your own runner)
```
models/
├── staging/          # 1:1 with sources: rename, type, clean. NO business logic.
│   ├── stg_<source>__<entity>.sql
│   └── schema.yml    # not_null + unique on every key, relationships on FKs
└── marts/            # business logic, one definition per concept, owned
    ├── mart_<domain>__<question>.sql
    └── schema.yml
seeds/                # small reference CSVs, committed
```

## Naming rules
- `stg_` prefix = staging; `mart_` (or `fct_`/`dim_`) = consumable
- One model = one SELECT = one concern; if you need a scratchpad, use CTEs
- Model name == file name == table name. No exceptions, no `_v2`, no `_final`

## The four tests that catch most bugs
```yaml
- {type: not_null, column: <every key + every measure you bill on>}
- {type: unique,   column: <every primary key>}
- {type: accepted_values, column: <every enum/status>, values: [...]}
- {type: relationships, column: <fk>, to: <parent_model>, to_column: <pk>}
```
Compile target (memorize the shape): a query returning VIOLATING rows; 0 = pass.

## Transformation PR review checklist
- [ ] Every new model has not_null + unique on its grain key
- [ ] refs used everywhere — zero hard-coded table names
- [ ] Staging models contain no WHERE clauses on business status
- [ ] Business definitions appear in exactly one mart (grep before adding)
- [ ] ORDER BY only in final marts that promise ordering (it costs)
- [ ] Run order verified locally: `python main.py` (or `dbt build`) green
- [ ] A test would fail if the model's core promise broke (sabotage-test it once)

## Cycle policy
A ref cycle is a modeling error, full stop. The fix is extracting the shared
concept into an upstream model — never "run it twice until it settles".
