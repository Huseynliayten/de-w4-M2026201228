# Week 4 Execution Report (M2026201228)

## Summary Metrics from logs/pipeline.log and Gold Warehouse (2026-11-01 to 2026-11-07)
- Total log lines: 473.
- Bronze page save events: 80; HTTP 429 transient responses: 9; HTTP 503 transient responses: 9; logged retry attempts: 298.
- Longest wait time: 2.0s (via Retry-After header on HTTP 429 responses).
- Highest PM2.5 > 35 exceedance: 9 hours tied on sensor S44-3 (2026-11-02, city=Lənkəran, max_pm25=60.4, avg_temp_c=11.77) and sensor S44-1 (2026-11-07, city=Lənkəran, max_pm25=44.1, avg_temp_c=12.37), with S44-3 on 2026-11-02 reaching the peak PM2.5 value of 60.4.
- Idempotency check: repeating the 2026-11-03 load produced inserted_rows=0, updated_rows=0, and unchanged_rows=3 in gold_load_audit while keeping gold_sensor_daily row count unchanged at 21 (7 days x 3 sensors, city=Lənkəran).

## Practical Tip Takeaway
Adding random jitter to exponential backoff prevents synchronized retry bursts when multiple clients back off simultaneously.
