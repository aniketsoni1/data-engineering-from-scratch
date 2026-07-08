"""Data contracts: producer promises, machine-enforced at the border.

A contract is a versioned document: columns (name, type, nullability),
semantic constraints, owner, and SLA. Two enforcement points:

  * consumer side  — validate_batch() at ingestion: does the data honor
    the contract version we pinned?
  * producer side  — classify_contract_change() in the producer's CI:
    is the proposed new contract additive (minor bump) or breaking
    (major bump + migration window)?

The phase 18 postmortem is what happens when neither exists.
"""

from __future__ import annotations

from typing import Any

CONTRACT_V1: dict[str, Any] = {
    "name": "orders_feed",
    "version": "1.2.0",
    "owner": "partner-integrations",
    "columns": {
        "order_id": {"type": "int", "nullable": False},
        "customer_id": {"type": "str", "nullable": False},
        "amount": {"type": "float", "nullable": False, "min": 0},
        "currency": {"type": "str", "nullable": False, "accepted": ["USD", "EUR"]},
        "note": {"type": "str", "nullable": True},
    },
}

_PY_TYPES = {"int": int, "float": (int, float), "str": str}


def validate_batch(rows: list[dict], contract: dict) -> list[str]:
    """Return violations ([] = batch honors the contract)."""
    errors: list[str] = []
    cols = contract["columns"]
    for i, row in enumerate(rows):
        missing = set(cols) - set(row)
        extra = set(row) - set(cols)
        if missing:
            errors.append(f"row {i}: missing columns {sorted(missing)}")
        if extra:
            errors.append(f"row {i}: undeclared columns {sorted(extra)}")
        for name, spec in cols.items():
            if name not in row:
                continue
            value = row[name]
            if value is None:
                if not spec["nullable"]:
                    errors.append(f"row {i}: {name} is null but contract says NOT NULL")
                continue
            if not isinstance(value, _PY_TYPES[spec["type"]]):
                errors.append(f"row {i}: {name}={value!r} is not {spec['type']}")
                continue
            if "min" in spec and value < spec["min"]:
                errors.append(f"row {i}: {name}={value} below min {spec['min']}")
            if "accepted" in spec and value not in spec["accepted"]:
                errors.append(f"row {i}: {name}={value!r} not in {spec['accepted']}")
    return errors


def classify_contract_change(old: dict, new: dict) -> dict[str, Any]:
    """Semver discipline for schemas: what bump does this change require?"""
    old_cols, new_cols = old["columns"], new["columns"]
    breaking: list[str] = []
    additive: list[str] = []

    for name in old_cols:
        if name not in new_cols:
            breaking.append(f"removed column {name}")
        else:
            o, n = old_cols[name], new_cols[name]
            if o["type"] != n["type"]:
                breaking.append(f"{name}: type {o['type']} -> {n['type']}")
            if o["nullable"] is False and n["nullable"] is True:
                breaking.append(f"{name}: NOT NULL promise withdrawn")
            if "accepted" in o and set(o["accepted"]) - set(n.get("accepted", o["accepted"])):
                breaking.append(f"{name}: accepted values narrowed for consumers... widened set")
    for name, spec in new_cols.items():
        if name not in old_cols:
            (additive if spec["nullable"] else breaking).append(
                f"added column {name}"
                + ("" if spec["nullable"] else " (NOT NULL breaks old producers)")
            )

    required = "major" if breaking else ("minor" if additive else "patch")
    return {"breaking": breaking, "additive": additive, "required_bump": required}
