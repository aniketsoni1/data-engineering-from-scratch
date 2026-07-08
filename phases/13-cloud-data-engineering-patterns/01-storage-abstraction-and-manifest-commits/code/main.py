"""Cloud-agnostic lake patterns: URI abstraction + manifest commits.

Two patterns that make pipelines portable between a laptop and any cloud:

1. **Storage abstraction.** Code speaks `ObjectStore` (put/get/list/exists);
   configs speak URIs (`file:///...`, `s3://bucket/prefix`). Swapping local
   disk for S3/GCS/MinIO is a config change plus one adapter class — the
   pipeline logic never changes. (`LocalStore` here; a MinIO/S3 adapter has
   the same five methods backed by boto3.)

2. **Manifest commits.** Object stores have no rename-directory and no
   multi-file transactions. The lake answer: write data files under a
   unique snapshot prefix, then atomically swap ONE small pointer — the
   manifest — listing exactly the files (with sizes + checksums) that make
   up the current table version. Readers resolve the manifest first, so
   they see the old snapshot or the new snapshot, never a half-written mix.
   This is the core mechanism inside Iceberg/Delta/Hudi, at 1:1000 scale.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

LESSON_DIR = Path(__file__).resolve().parents[1]
SAMPLE_CSV = LESSON_DIR / "data" / "sample" / "shipments.csv"


@dataclass(frozen=True)
class StorageLocation:
    """Parsed storage URI: scheme + bucket/root + key prefix."""

    scheme: str  # "file" | "s3"
    bucket: str  # bucket name (s3) or root dir (file)
    prefix: str  # key prefix inside the bucket/root


def parse_uri(uri: str) -> StorageLocation:
    """`s3://lake/gold/x` → (s3, lake, gold/x); `file:///tmp/lake` → (file, /tmp/lake, '')."""
    parsed = urlparse(uri)
    if parsed.scheme == "s3":
        return StorageLocation("s3", parsed.netloc, parsed.path.lstrip("/"))
    if parsed.scheme == "file":
        return StorageLocation("file", parsed.path, "")
    raise ValueError(f"unsupported storage scheme: {parsed.scheme!r} (use file:// or s3://)")


class LocalStore:
    """ObjectStore adapter over a local directory.

    The five-method contract (put/get/list_keys/exists/delete) is the whole
    interface — an S3/MinIO adapter implements the same five with boto3.
    """

    def __init__(self, root: Path):
        self.root = Path(root)

    def _p(self, key: str) -> Path:
        return self.root / key

    def put(self, key: str, data: bytes) -> None:
        path = self._p(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)  # atomic within the filesystem

    def get(self, key: str) -> bytes:
        return self._p(key).read_bytes()

    def list_keys(self, prefix: str = "") -> list[str]:
        if not self.root.is_dir():
            return []
        return sorted(
            p.relative_to(self.root).as_posix()
            for p in self.root.rglob("*")
            if p.is_file() and p.relative_to(self.root).as_posix().startswith(prefix)
        )

    def exists(self, key: str) -> bool:
        return self._p(key).is_file()

    def delete(self, key: str) -> None:
        self._p(key).unlink(missing_ok=True)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_snapshot(
    store: LocalStore, table: str, snapshot_id: str, partitions: dict[str, bytes]
) -> dict:
    """Stage a full table snapshot under a unique prefix, then commit it by
    swapping the manifest pointer. Returns the manifest dict.

    Layout:
        <table>/snapshots/<snapshot_id>/<partition>.csv     (immutable data)
        <table>/manifest.json                               (THE pointer)
    """
    files = []
    for partition, data in sorted(partitions.items()):
        key = f"{table}/snapshots/{snapshot_id}/{partition}.csv"
        store.put(key, data)
        files.append({"key": key, "bytes": len(data), "sha256": _sha256(data)})

    manifest = {"table": table, "snapshot_id": snapshot_id, "files": files}
    # THE COMMIT: one small atomic write flips readers to the new snapshot.
    store.put(f"{table}/manifest.json", json.dumps(manifest, indent=2).encode())
    return manifest


def read_table(store: LocalStore, table: str, verify: bool = True) -> dict[str, bytes]:
    """Resolve the manifest, then read exactly the files it lists.

    Never lists the snapshots directory — orphaned files from failed commits
    are invisible by construction. With verify=True, checksums are enforced:
    corruption becomes a loud error instead of quiet wrong numbers.
    """
    manifest = json.loads(store.get(f"{table}/manifest.json"))
    out: dict[str, bytes] = {}
    for f in manifest["files"]:
        data = store.get(f["key"])
        if verify and _sha256(data) != f["sha256"]:
            raise OSError(f"checksum mismatch for {f['key']} — refusing to serve corrupt data")
        partition = Path(f["key"]).stem
        out[partition] = data
    return out


def partition_by_region(csv_bytes: bytes) -> dict[str, bytes]:
    """Split the shipments CSV into region partitions (pure function)."""
    lines = csv_bytes.decode("utf-8").strip().splitlines()
    header, rows = lines[0], lines[1:]
    parts: dict[str, list[str]] = {}
    for row in rows:
        region = row.split(",")[1]
        parts.setdefault(f"region={region}", []).append(row)
    return {
        name: ("\n".join([header] + rows_) + "\n").encode() for name, rows_ in sorted(parts.items())
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uri", default=f"file://{Path(__file__).parent / '_workdir' / 'lake'}")
    args = parser.parse_args()

    loc = parse_uri(args.uri)
    if loc.scheme != "file":
        print("This lesson ships the LocalStore adapter; s3:// URIs parse but need boto3.")
        return 1
    store = LocalStore(Path(loc.bucket))

    partitions = partition_by_region(SAMPLE_CSV.read_bytes())
    manifest = write_snapshot(store, "shipments", "snap-001", partitions)
    print(f"committed snapshot {manifest['snapshot_id']} with {len(manifest['files'])} files")
    table = read_table(store, "shipments")
    for name, data in table.items():
        print(f"  {name}: {len(data.decode().strip().splitlines()) - 1} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
