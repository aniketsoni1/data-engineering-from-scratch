import copy
import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "pattern_contracts", Path(__file__).parent / "example.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)

GOOD_ROW = {"order_id": 1, "customer_id": "c1", "amount": 9.5, "currency": "USD", "note": None}


def test_conforming_batch_passes_clean():
    assert m.validate_batch([GOOD_ROW], m.CONTRACT_V1) == []


def test_violations_are_specific_and_row_addressed():
    bad = {**GOOD_ROW, "amount": -5, "currency": "GBP"}
    errors = m.validate_batch([GOOD_ROW, bad], m.CONTRACT_V1)
    assert any("row 1: amount=-5 below min 0" in e for e in errors)
    assert any("row 1: currency='GBP' not in" in e for e in errors)


def test_null_policy_enforced_per_column():
    errors = m.validate_batch([{**GOOD_ROW, "customer_id": None}], m.CONTRACT_V1)
    assert errors == ["row 0: customer_id is null but contract says NOT NULL"]
    assert m.validate_batch([{**GOOD_ROW, "note": None}], m.CONTRACT_V1) == []


def test_undeclared_and_missing_columns_are_caught():
    errors = m.validate_batch([{**GOOD_ROW, "surprise": 1}], m.CONTRACT_V1)
    assert any("undeclared columns ['surprise']" in e for e in errors)
    row = dict(GOOD_ROW)
    row.pop("amount")
    errors = m.validate_batch([row], m.CONTRACT_V1)
    assert any("missing columns ['amount']" in e for e in errors)


def test_nullable_addition_is_minor_removal_is_major():
    new = copy.deepcopy(m.CONTRACT_V1)
    new["columns"]["channel"] = {"type": "str", "nullable": True}
    assert m.classify_contract_change(m.CONTRACT_V1, new)["required_bump"] == "minor"

    gone = copy.deepcopy(m.CONTRACT_V1)
    del gone["columns"]["currency"]
    outcome = m.classify_contract_change(m.CONTRACT_V1, gone)
    assert outcome["required_bump"] == "major"
    assert "removed column currency" in outcome["breaking"]


def test_type_change_and_withdrawn_not_null_are_major():
    changed = copy.deepcopy(m.CONTRACT_V1)
    changed["columns"]["order_id"]["type"] = "str"
    changed["columns"]["customer_id"]["nullable"] = True
    outcome = m.classify_contract_change(m.CONTRACT_V1, changed)
    assert outcome["required_bump"] == "major"
    assert any("order_id: type int -> str" in b for b in outcome["breaking"])
    assert any("NOT NULL promise withdrawn" in b for b in outcome["breaking"])
