# Technical Decisions Journal (M2026201228)

## 1. Retry Count and Delay Strategy
- Decision: Up to 6 retry attempts using exponential backoff plus random jitter, honoring Retry-After headers for transient HTTP 429 and 503 responses.
- Rejected alternative: Failing immediately on transient errors or using a fixed sleep interval without jitter.
- Reason: Immediate failure drops valid daily slices on an unreliable endpoint, while fixed unjittered delays risk synchronized retry spikes.

## 2. Idempotency Method
- Decision: Composite key (sensor, day) on gold_sensor_daily with staging upsert, IS DISTINCT FROM comparison to skip no-op updates, and audit tracking in gold_load_audit.
- Rejected alternative: Blind INSERT appends or full table truncate-and-reload on every run.
- Reason: Blind inserts create duplicate sensor-day rows on re-runs, and full table overwrites do unnecessary work and lack per-run change accounting.

## 3. Partitioning Strategy
- Decision: Daily partitioning across layers (Bronze date=YYYY-MM-DD folders, Silver readings_<YYYY-MM-DD>.parquet files, and Gold day column per sensor).
- Rejected alternative: Storing all days in a single monolithic file and single-batch load without daily boundaries.
- Reason: Daily boundaries isolate bad or retried days, support clean date-level backfills (such as 2026-11-01 to 2026-11-07), and keep incremental processing fast.
