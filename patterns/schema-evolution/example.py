"""Schema evolution: read yesterday's files with today's schema, safely.

Long-lived datasets accumulate files written under different schema
versions. The reader's job: classify each change (safe vs breaking),
then read heterogeneous files through one TARGET schema — missing
columns become NULLs, safe type promotions are cast, breaking changes
refuse loudly.

    safe:     add nullable column · widen int32→int64 · int→float
    breaking: drop/rename column · narrow type · incompatible cast
"""

from __future__ import annotations

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

#: promotions we accept silently (old -> allowed new)
SAFE_PROMOTIONS = {
    (pa.int32(), pa.int64()),
    (pa.int64(), pa.float64()),
    (pa.int32(), pa.float64()),
    (pa.float32(), pa.float64()),
}


def classify_change(old: pa.Schema, new: pa.Schema) -> dict[str, list[str]]:
    """Diff two schema versions into added/removed/promoted/breaking."""
    report: dict[str, list[str]] = {"added": [], "removed": [], "promoted": [], "breaking": []}
    old_fields = {f.name: f.type for f in old}
    new_fields = {f.name: f.type for f in new}
    for name in new_fields:
        if name not in old_fields:
            report["added"].append(name)
    for name, old_t in old_fields.items():
        if name not in new_fields:
            report["removed"].append(name)  # breaking by definition
            report["breaking"].append(f"{name}: removed")
        elif old_t != new_fields[name]:
            if (old_t, new_fields[name]) in SAFE_PROMOTIONS:
                report["promoted"].append(f"{name}: {old_t} -> {new_fields[name]}")
            else:
                report["breaking"].append(f"{name}: {old_t} -> {new_fields[name]}")
    return report


def read_with_target_schema(files: list[Path], target: pa.Schema) -> pa.Table:
    """Read v1+v2+... files as ONE table shaped by the target schema.

    Per file: missing columns are filled with NULLs, present columns are
    cast (safe promotions only — pyarrow raises on lossy casts, which is
    exactly the behaviour we want at a data boundary).
    """
    tables = []
    for f in files:
        t = pq.read_table(f)
        arrays = []
        for field in target:
            if field.name in t.column_names:
                arrays.append(t.column(field.name).cast(field.type))
            else:
                arrays.append(pa.nulls(len(t), field.type))
        tables.append(pa.Table.from_arrays(arrays, schema=target))
    return pa.concat_tables(tables)
