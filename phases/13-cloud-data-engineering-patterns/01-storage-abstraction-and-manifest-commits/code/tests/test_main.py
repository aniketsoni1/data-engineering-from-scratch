"""Storage abstraction + manifest-commit semantics, incl. torn-commit drills."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_MAIN = Path(__file__).resolve().parents[1] / "main.py"
_spec = importlib.util.spec_from_file_location("lesson_13_01_main", _MAIN)
main = importlib.util.module_from_spec(_spec)
assert _spec.loader
sys.modules[_spec.name] = main
_spec.loader.exec_module(main)

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample" / "shipments.csv"


def test_uri_parsing_for_both_worlds():
    s3 = main.parse_uri("s3://prod-lake/gold/shipments")
    assert (s3.scheme, s3.bucket, s3.prefix) == ("s3", "prod-lake", "gold/shipments")
    local = main.parse_uri("file:///tmp/lake")
    assert (local.scheme, local.bucket) == ("file", "/tmp/lake")
    with pytest.raises(ValueError, match="unsupported storage scheme"):
        main.parse_uri("ftp://old-school/lake")


def test_partitioning_is_pure_and_complete():
    parts = main.partition_by_region(SAMPLE.read_bytes())
    assert set(parts) == {"region=eu", "region=us", "region=apac"}
    total_rows = sum(len(p.decode().strip().splitlines()) - 1 for p in parts.values())
    assert total_rows == 8  # nothing lost, nothing invented
    assert all(p.decode().splitlines()[0].startswith("shipment_id") for p in parts.values())


def test_snapshot_commit_and_read_roundtrip(tmp_path):
    store = main.LocalStore(tmp_path)
    parts = main.partition_by_region(SAMPLE.read_bytes())
    manifest = main.write_snapshot(store, "shipments", "snap-001", parts)
    assert len(manifest["files"]) == 3
    table = main.read_table(store, "shipments")
    assert table == parts  # byte-exact roundtrip


def test_readers_never_see_a_half_written_snapshot(tmp_path):
    """Torn-commit drill: stage snap-002's data files WITHOUT the manifest
    swap (as if the writer died mid-commit). Readers must still get snap-001,
    completely and only."""
    store = main.LocalStore(tmp_path)
    v1 = main.partition_by_region(SAMPLE.read_bytes())
    main.write_snapshot(store, "shipments", "snap-001", v1)

    # Writer dies here: files staged, manifest NOT swapped.
    store.put("shipments/snapshots/snap-002/region=eu.csv", b"header\ncorrupt,partial")

    table = main.read_table(store, "shipments")
    assert table == v1  # old snapshot, fully intact
    assert "corrupt" not in table["region=eu"].decode()


def test_new_commit_atomically_flips_all_partitions(tmp_path):
    store = main.LocalStore(tmp_path)
    v1 = main.partition_by_region(SAMPLE.read_bytes())
    main.write_snapshot(store, "shipments", "snap-001", v1)

    v2 = {k: v.replace(b"in_transit", b"delivered") for k, v in v1.items()}
    main.write_snapshot(store, "shipments", "snap-002", v2)

    table = main.read_table(store, "shipments")
    assert table == v2
    assert b"in_transit" not in b"".join(table.values())


def test_checksum_verification_catches_corruption(tmp_path):
    store = main.LocalStore(tmp_path)
    parts = main.partition_by_region(SAMPLE.read_bytes())
    manifest = main.write_snapshot(store, "shipments", "snap-001", parts)

    # A bit flips at rest in one data file.
    victim = manifest["files"][0]["key"]
    store.put(victim, store.get(victim).replace(b"delivered", b"deliverex"))

    with pytest.raises(OSError, match="checksum mismatch"):
        main.read_table(store, "shipments", verify=True)


def test_manifest_lists_sizes_and_checksums_for_audit(tmp_path):
    store = main.LocalStore(tmp_path)
    parts = main.partition_by_region(SAMPLE.read_bytes())
    main.write_snapshot(store, "shipments", "snap-001", parts)
    manifest = json.loads(store.get("shipments/manifest.json"))
    for f in manifest["files"]:
        assert set(f) == {"key", "bytes", "sha256"}
        assert f["bytes"] == len(store.get(f["key"]))
