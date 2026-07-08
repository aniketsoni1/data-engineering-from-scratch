# docker/ — optional infrastructure

Nothing in this directory is required. Every lesson, test, and workflow runs
with plain Python. These composes exist for learners who want to point the
curriculum's logic at real infrastructure.

| File | What it starts | Pairs with |
|---|---|---|
| `docker-compose.streaming.yml` | Redpanda (Kafka-compatible, single node) | phase 12 — produce the lesson's event batches to a real topic |

MinIO tip (mock S3 for phase 13): `docker run -p 9000:9000 -p 9001:9001 minio/minio server /data --console-address ":9001"` —
then implement the five-method `ObjectStore` adapter with boto3 against `http://localhost:9000`.
