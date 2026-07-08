import importlib.util
import sys
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "cap_c360", Path(__file__).parents[1] / "src" / "identity.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)


def test_normalizers_handle_the_usual_mess():
    assert m.normalize_email("  Ada@Example.COM ") == "ada@example.com"
    assert m.normalize_email("not-an-email") is None
    assert m.normalize_phone("+1 (555) 010-1234") == "5550101234"
    assert m.normalize_phone("123") is None


def test_transitive_clustering_across_identifier_types():
    # crm↔shop share an email; shop↔support share a phone → ONE human.
    clusters = m.resolve(
        [
            {"record_id": "crm:1", "email": "ada@example.com"},
            {"record_id": "shop:9", "email": "ADA@example.com", "phone": "555-010-1234"},
            {"record_id": "sup:4", "phone": "+1 555 010 1234"},
            {"record_id": "crm:2", "email": "grace@example.com"},
        ]
    )
    sizes = sorted(len(v) for v in clusters.values())
    assert sizes == [1, 3]


def test_no_shared_identifiers_means_no_merging():
    clusters = m.resolve(
        [
            {"record_id": "a", "email": "x@x.com"},
            {"record_id": "b", "email": "y@y.com"},
        ]
    )
    assert len(clusters) == 2


def test_every_record_lands_in_exactly_one_cluster():
    records = [{"record_id": f"r{i}", "email": f"u{i % 3}@x.com"} for i in range(9)]
    clusters = m.resolve(records)
    flat = sorted(rid for members in clusters.values() for rid in members)
    assert flat == sorted(r["record_id"] for r in records)


def test_clustering_is_order_independent():
    records = [
        {"record_id": "crm:1", "email": "ada@example.com"},
        {"record_id": "shop:9", "email": "ada@example.com", "phone": "5550101234"},
        {"record_id": "sup:4", "phone": "15550101234"},
    ]
    a = m.resolve(records)
    b = m.resolve(list(reversed(records)))
    assert sorted(map(tuple, a.values())) == sorted(map(tuple, b.values()))
