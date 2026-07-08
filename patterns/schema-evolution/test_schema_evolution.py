import importlib.util
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

_spec = importlib.util.spec_from_file_location(
    "pattern_schemaevo", Path(__file__).parent / "example.py"
)
m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = m
_spec.loader.exec_module(m)

V1 = pa.schema([("id", pa.int32()), ("amount", pa.float64())])
V2 = pa.schema([("id", pa.int64()), ("amount", pa.float64()), ("channel", pa.string())])


def _write(tmp_path, name, schema, rows):
    path = tmp_path / name
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), path)
    return path


def test_classify_add_and_promotion_as_safe():
    report = m.classify_change(V1, V2)
    assert report["added"] == ["channel"]
    assert report["promoted"] == ["id: int32 -> int64"]
    assert report["breaking"] == []


def test_classify_remove_and_narrow_as_breaking():
    narrowed = pa.schema([("id", pa.int8())])
    report = m.classify_change(V1, narrowed)
    assert "amount: removed" in report["breaking"]
    assert any("int32 -> int8" in b for b in report["breaking"])


def test_reading_old_and_new_files_through_target_schema(tmp_path):
    f1 = _write(tmp_path, "v1.parquet", V1, [{"id": 1, "amount": 9.5}])
    f2 = _write(tmp_path, "v2.parquet", V2, [{"id": 2, "amount": 3.25, "channel": "web"}])
    table = m.read_with_target_schema([f1, f2], V2)
    assert table.schema.equals(V2)
    assert table.num_rows == 2
    assert table.column("channel").to_pylist() == [None, "web"]  # v1 backfilled with NULL


def test_safe_promotion_casts_old_ints_up(tmp_path):
    f1 = _write(tmp_path, "v1.parquet", V1, [{"id": 7, "amount": 1.0}])
    table = m.read_with_target_schema([f1], V2)
    assert table.column("id").type == pa.int64()
    assert table.column("id").to_pylist() == [7]


def test_lossy_cast_refuses_loudly(tmp_path):
    f2 = _write(tmp_path, "v2.parquet", V2, [{"id": 2**40, "amount": 1.0, "channel": "x"}])
    narrow_target = pa.schema(
        [("id", pa.int32()), ("amount", pa.float64()), ("channel", pa.string())]
    )
    with pytest.raises(pa.lib.ArrowInvalid):
        m.read_with_target_schema([f2], narrow_target)
