# Week 4 Execution Report (M2026201228)

## Log & Pipeline Metrics (logs/pipeline.log, 2026-11-01 to 2026-11-07)
- Total log lines: 118; Bronze page save events logged: 45 across the 7-day window (504 hourly readings total, 0 dropped rows).
- Transient errors & retries: 9 x status=429 and 9 x status=503 (18 transient responses), with 18 retry entries logged and max Retry-After wait of 2.0s.
- Gold table (gold_sensor_daily): 21 rows (7 days x 3 sensors: S44-1, S44-2, S44-3).
- Highest PM2.5 > 35 exceedance: 9 hours tied on S44-3 (2026-11-02, max_pm25=60.4, avg_temp_c=11.77) and S44-1 (2026-11-07, max_pm25=44.1, avg_temp_c=12.37), with S44-3 on 2026-11-02 recording the highest peak PM2.5 (60.4).
- Idempotency check: repeated 2026-11-03 loads produced inserted_rows=0, updated_rows=0, unchanged_rows=3 in gold_load_audit while keeping COUNT(*) unchanged.
- Tip takeaway: Combining exponential backoff with random jitter prevents synchronized retry spikes when multiple clients hit rate-limited endpoints.
