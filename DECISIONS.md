# Technical Decisions (M2026201228)

1. Retry: up to 6 attempts with backoff + jitter and Retry-After for 429/503 (rejected: no retry or fixed sleep without jitter).
2. Idempotency: PRIMARY KEY (sensor, day) with staging upsert and IS DISTINCT FROM + gold_load_audit (rejected: blind insert or full table overwrite).
3. Partitioning: daily partitions per date/sensor/day (rejected: single monolithic file/table).
