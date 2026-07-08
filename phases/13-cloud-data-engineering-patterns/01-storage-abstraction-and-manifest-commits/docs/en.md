---
title: Storage Abstraction & Manifest Commits
phase: 13-cloud-data-engineering-patterns
lesson: 01-storage-abstraction-and-manifest-commits
tags: [cloud, object-storage, manifests, atomicity, s3, table-formats]
tools: [python]
estimated_time_minutes: 120
difficulty: advanced
artifact: outputs/artifact.md
---

# Storage Abstraction & Manifest Commits

"Move it to the cloud" breaks two assumptions your laptop quietly gave you: that
renames are atomic, and that a directory *is* a table. Object stores offer neither.
This lesson builds the two patterns that fill the gap — a storage interface that makes
cloud vs local a config choice, and the manifest-commit trick that gives multi-file
writes all-or-nothing semantics. The second one is the beating heart of Iceberg, Delta
Lake, and Hudi; you will build it in 40 lines and never again wonder what those
projects "actually do".

## The real-world problem

Your gold table is 3 Parquet files on S3, refreshed nightly by overwriting the prefix.
One night the writer dies after uploading file 2 of 3. There is no rollback — S3 has no
directory rename, no multi-object transaction. Morning dashboards read one new file,
one new file, one *old* file: numbers that are not yesterday's and not today's but a
chimera of both, with no error anywhere. Meanwhile your local tests never caught it,
because `os.replace` on a laptop *is* atomic and the code "worked". Two design gaps,
one incident.

## Concepts

- **The five-method interface.** `put / get / list_keys / exists / delete` is enough
  to express a lake. Code depends on the interface; `LocalStore` implements it over a
  directory; an S3/MinIO adapter implements it with boto3 — five methods, same tests.
  URIs (`file://`, `s3://`) select the adapter from config. (Same dependency-injection
  move as the `Transport` in phase 04.)
- **Immutable data files + one mutable pointer.** Snapshot files are written under a
  unique prefix and *never modified*. The only thing that ever changes is one tiny
  JSON — the **manifest** — listing exactly which files (key, bytes, sha256) form the
  current table version. Writers stage everything, then swap the pointer last.
- **Readers resolve the manifest first** and read *only* what it lists. Files from a
  torn commit are invisible by construction — not filtered out, *never seen*.
- **Checksums make corruption loud.** `verify=True` turns a flipped bit into
  `OSError: checksum mismatch` instead of silently wrong aggregates.
- **This is exactly how the grown-up table formats work** — Iceberg's metadata files,
  Delta's transaction log — plus snapshots history, schema evolution, and compaction
  on top. Build the kernel once; the products become legible.

## Build it

`code/main.py`: `parse_uri` → `StorageLocation`; `LocalStore` (five methods, atomic
`put` via tmp+replace); `write_snapshot` (stage files → compute checksums → swap
manifest **last**); `read_table` (manifest-first reads + verification);
`partition_by_region` (a pure partitioner for the sample data).

```bash
cd phases/13-cloud-data-engineering-patterns/01-storage-abstraction-and-manifest-commits/code
python main.py
```

## Use it

The test to savor is `test_readers_never_see_a_half_written_snapshot`: it stages a
corrupt `snap-002` file and *does not* swap the manifest — simulating the writer dying
mid-commit — then proves readers still get `snap-001`, complete and untouched. That
single test is the difference between this design and the incident in the opening
story. The checksum drill flips one byte at rest and watches the read refuse to serve
it.

## Production considerations

- **Use a real table format in production** (Iceberg/Delta/Hudi) — you now know what
  they solve: atomic visibility, snapshot isolation, and file-level statistics. This
  lesson is why their docs will read like a familiar story.
- **The pointer swap must be atomic on your store.** S3 PUT of a single object is
  atomic; overwriting the same manifest key relies on read-after-write consistency
  (S3 has it since 2020). Formats like Iceberg add optimistic concurrency (compare-
  and-swap on the pointer) for multiple writers — one writer per table is the simple
  policy until you need more.
- **Garbage collection is a real job**: orphaned snapshot files from failed commits
  and superseded snapshots accumulate; expire them on a schedule *by age and
  reference*, never by "delete everything not in the current manifest" while a writer
  might be staging.
- **Local MinIO gives you a real S3 API on your laptop** (`docker run minio/minio`) —
  the same five-method adapter, integration-tested for free.
- **Egress and request costs**: manifest-first reads also *save money* — one small GET
  plus exactly the data files needed, no LIST storms.

## The artifact

`outputs/artifact.md` — the **Object-Store Lake Survival Guide**: the five-method
interface, the commit protocol as a numbered ritual, and the cloud-migration
checklist.

## Further reading

- Iceberg spec (read "table metadata" and smile) — https://iceberg.apache.org/spec/
- Delta Lake transaction log protocol
- `patterns/idempotent-pipelines` — the sibling discipline for writers
