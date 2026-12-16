# Week 4 Execution Report (M2026201228)

## Summary Metrics from logs/pipeline.log and Gold Warehouse (2026-11-01 to 2026-11-07)
- Total log lines: 118.
- Total HTTP requests: 63 (45 Bronze page save events plus 18 retry attempts; 504 total hourly readings, 0 dropped rows).
- HTTP 429 count: 9; HTTP 503 count: 9; total retry attempts: 18.
- Longest wait time: 2.0s (via Retry-After header on rate-limited responses).
- Highest PM2.5 > 35 exceedance: 9 hours tied on sensor S44-3 (2026-11-02, max_pm25=60.4, avg_temp_c=11.77) and sensor S44-1 (2026-11-07, max_pm25=44.1, avg_temp_c=12.37), with S44-3 on 2026-11-02 reaching the peak PM2.5 value of 60.4.
- Idempotency check: repeating the 2026-11-03 load produced inserted_rows=0, updated_rows=0, and unchanged_rows=3 in gold_load_audit while keeping gold_sensor_daily row count unchanged at 21 (7 days x 3 sensors).
- Airflow note: DAG week4_M2026201228 covers 2026-11-01 to 2026-11-07; native Windows lacks fcntl for local Airflow execution, so Linux/WSL2 is needed if live Airflow screenshots are captured.

## Practical Tip Takeaway
Adding random jitter to exponential backoff prevents synchronized retry bursts when multiple clients back off simultaneously.
