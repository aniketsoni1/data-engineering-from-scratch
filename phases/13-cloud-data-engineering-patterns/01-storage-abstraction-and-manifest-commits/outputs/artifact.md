# Artifact — Object-Store Lake Survival Guide

## The five-method interface (define once, adapt everywhere)
```python
class ObjectStore(Protocol):
    def put(self, key: str, data: bytes) -> None: ...
    def get(self, key: str) -> bytes: ...
    def list_keys(self, prefix: str = "") -> list[str]: ...
    def exists(self, key: str) -> bool: ...
    def delete(self, key: str) -> None: ...
```
Adapters: LocalStore (dev/tests) · S3/MinIO via boto3 · GCS via google-cloud-storage.
Config chooses via URI scheme. Pipeline code never mentions a vendor.

## The manifest-commit ritual (memorize the order)
1. Choose a UNIQUE snapshot id (ULID/timestamp+random). Never reuse.
2. Write every data file under `table/snapshots/<id>/…` — immutable, never edited.
3. Compute size + sha256 per file as you write.
4. Build the manifest: `{table, snapshot_id, files:[{key,bytes,sha256}]}`.
5. LAST ACTION: put `table/manifest.json`. This single write IS the commit.
6. Crash anywhere before step 5 → readers still on the old snapshot. Zero cleanup needed for correctness (GC later for cost).

## Reader rules
- Resolve the manifest first; read ONLY listed keys. Never LIST the data prefix to "discover" files.
- Verify checksums on read for critical tables (or on a scheduled audit for hot paths).
- Cache the manifest for the duration of one query/job, not longer (snapshot isolation for free).

## Cloud migration checklist (laptop lake → object store)
- [ ] All storage access goes through the interface (grep for open()/Path() leaks in pipeline code)
- [ ] URIs in config, not code; dev uses file://, staging uses MinIO, prod uses s3://gs://
- [ ] Writers follow the commit ritual; a torn-commit chaos test exists
- [ ] One writer per table (or CAS on the pointer if you truly need more)
- [ ] GC job for orphaned snapshots: age-based, alerts on volume
- [ ] Cost sanity: request counts (no LIST storms), lifecycle rules to cold storage
- [ ] When requirements grow (schema evolution, time travel, concurrent writers):
      adopt Iceberg/Delta — you already understand their core

## Failure → symptom → which rule saved you
| Failure | Without the pattern | With it |
|---|---|---|
| Writer dies mid-upload | chimera table, silent | old snapshot served; rule 5-6 |
| Bit rot in one file | wrong sums, silent | checksum OSError; reader rule 2 |
| Two dashboards mid-refresh | mixed versions | manifest cached per query; rule 3 |
| Orphan files pile up | cost creep | GC job; migration checklist |
