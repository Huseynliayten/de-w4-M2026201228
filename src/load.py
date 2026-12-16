from datetime import datetime, timezone
from uuid import uuid4
import duckdb
import pandas as pd
from src.config import get_logger, settings

log = get_logger("load")

DDL_GOLD = """
CREATE TABLE IF NOT EXISTS gold_sensor_daily (
    sensor VARCHAR NOT NULL,
    day VARCHAR NOT NULL,
    city VARCHAR NOT NULL,
    avg_temp_c DOUBLE NOT NULL,
    max_pm25 DOUBLE NOT NULL,
    exceed_35_hours INTEGER NOT NULL,
    hours_count INTEGER NOT NULL,
    updated_at VARCHAR NOT NULL,
    PRIMARY KEY (sensor, day)
);
"""

DDL_AUDIT = """
CREATE TABLE IF NOT EXISTS gold_load_audit (
    run_id VARCHAR NOT NULL,
    day VARCHAR NOT NULL,
    loaded_at VARCHAR NOT NULL,
    incoming_rows INTEGER NOT NULL,
    inserted_rows INTEGER NOT NULL,
    updated_rows INTEGER NOT NULL,
    unchanged_rows INTEGER NOT NULL,
    total_gold_rows INTEGER NOT NULL
);
"""

DDL_STAGING = """
CREATE TEMP TABLE stg_gold_sensor_daily (
    sensor VARCHAR NOT NULL,
    day VARCHAR NOT NULL,
    city VARCHAR NOT NULL,
    avg_temp_c DOUBLE NOT NULL,
    max_pm25 DOUBLE NOT NULL,
    exceed_35_hours INTEGER NOT NULL,
    hours_count INTEGER NOT NULL
);
"""

SQL_INSERT_NEW = """
INSERT INTO gold_sensor_daily (
    sensor, day, city, avg_temp_c, max_pm25, exceed_35_hours, hours_count, updated_at
)
SELECT
    s.sensor, s.day, s.city, s.avg_temp_c, s.max_pm25, s.exceed_35_hours, s.hours_count, ?
FROM stg_gold_sensor_daily s
WHERE NOT EXISTS (
    SELECT 1 FROM gold_sensor_daily g WHERE g.sensor = s.sensor AND g.day = s.day
);
"""

SQL_UPDATE_CHANGED = """
UPDATE gold_sensor_daily AS g
SET
    city = s.city,
    avg_temp_c = s.avg_temp_c,
    max_pm25 = s.max_pm25,
    exceed_35_hours = s.exceed_35_hours,
    hours_count = s.hours_count,
    updated_at = ?
FROM stg_gold_sensor_daily AS s
WHERE g.sensor = s.sensor
  AND g.day = s.day
  AND (
        g.city IS DISTINCT FROM s.city
     OR g.avg_temp_c IS DISTINCT FROM s.avg_temp_c
     OR g.max_pm25 IS DISTINCT FROM s.max_pm25
     OR g.exceed_35_hours IS DISTINCT FROM s.exceed_35_hours
     OR g.hours_count IS DISTINCT FROM s.hours_count
  );
"""


def upsert_gold(gold_df: pd.DataFrame, expected_day: str | None = None) -> dict[str, int | str]:
    if gold_df.empty:
        raise ValueError("Gold DataFrame boşdur.")

    days_in_df = sorted({str(d) for d in gold_df["day"].unique()})
    if expected_day is not None and str(expected_day) not in days_in_df:
        raise ValueError(f"Gözlənilən gün ({expected_day}) datada tapılmadı: {days_in_df}")

    clean_df = gold_df[["sensor", "day", "city", "avg_temp_c", "max_pm25", "exceed_35_hours", "hours_count"]].copy()
    clean_df["sensor"] = clean_df["sensor"].astype(str)
    clean_df["day"] = clean_df["day"].astype(str)
    clean_df["city"] = clean_df["city"].astype(str)
    clean_df["avg_temp_c"] = clean_df["avg_temp_c"].astype(float)
    clean_df["max_pm25"] = clean_df["max_pm25"].astype(float)
    clean_df["exceed_35_hours"] = clean_df["exceed_35_hours"].astype(int)
    clean_df["hours_count"] = clean_df["hours_count"].astype(int)

    if clean_df.duplicated(subset=["sensor", "day"]).any():
        raise ValueError("Giriş datasında (sensor, day) üzrə təkrar açar var.")

    run_id = uuid4().hex[:8]
    loaded_at = datetime.now(timezone.utc).isoformat()
    incoming_rows = len(clean_df)
    settings.gold_db_path.parent.mkdir(parents=True, exist_ok=True)

    log.info("Gold yükləmə başladı: run_id=%s days=%s incoming=%s", run_id, days_in_df, incoming_rows)

    with duckdb.connect(str(settings.gold_db_path)) as con:
        con.execute("BEGIN TRANSACTION;")
        try:
            con.execute(DDL_GOLD)
            con.execute(DDL_AUDIT)
            con.execute("DROP TABLE IF EXISTS stg_gold_sensor_daily;")
            con.execute(DDL_STAGING)

            con.register("stg_src", clean_df)
            con.execute("""
                INSERT INTO stg_gold_sensor_daily
                SELECT sensor, day, city, avg_temp_c, max_pm25, exceed_35_hours, hours_count
                FROM stg_src;
            """)

            before_day_rows = con.execute("""
                SELECT COUNT(*) FROM gold_sensor_daily
                WHERE day IN (SELECT DISTINCT day FROM stg_gold_sensor_daily);
            """).fetchone()[0]

            changed_rows = con.execute("""
                SELECT COUNT(*)
                FROM gold_sensor_daily g
                JOIN stg_gold_sensor_daily s
                  ON g.sensor = s.sensor AND g.day = s.day
                WHERE g.city IS DISTINCT FROM s.city
                   OR g.avg_temp_c IS DISTINCT FROM s.avg_temp_c
                   OR g.max_pm25 IS DISTINCT FROM s.max_pm25
                   OR g.exceed_35_hours IS DISTINCT FROM s.exceed_35_hours
                   OR g.hours_count IS DISTINCT FROM s.hours_count;
            """).fetchone()[0]

            con.execute(SQL_INSERT_NEW, [loaded_at])
            con.execute(SQL_UPDATE_CHANGED, [loaded_at])

            after_day_rows = con.execute("""
                SELECT COUNT(*) FROM gold_sensor_daily
                WHERE day IN (SELECT DISTINCT day FROM stg_gold_sensor_daily);
            """).fetchone()[0]

            total_gold_rows = con.execute("SELECT COUNT(*) FROM gold_sensor_daily;").fetchone()[0]
            inserted_rows = max(0, int(after_day_rows - before_day_rows))
            updated_rows = int(changed_rows)
            unchanged_rows = max(0, int(incoming_rows - inserted_rows - updated_rows))
            day_text = ",".join(days_in_df)

            con.execute(
                """
                INSERT INTO gold_load_audit (
                    run_id, day, loaded_at, incoming_rows, inserted_rows,
                    updated_rows, unchanged_rows, total_gold_rows
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                [run_id, day_text, loaded_at, incoming_rows, inserted_rows, updated_rows, unchanged_rows, total_gold_rows],
            )
            con.execute("COMMIT;")
        except Exception:
            con.execute("ROLLBACK;")
            log.error("Gold yükləmə geri qaytarıldı (ROLLBACK): run_id=%s", run_id, exc_info=True)
            raise

    log.info(
        "Gold yükləmə tamamlandı: run_id=%s day=%s inserted=%s updated=%s unchanged=%s total_rows=%s",
        run_id,
        ",".join(days_in_df),
        inserted_rows,
        updated_rows,
        unchanged_rows,
        total_gold_rows,
    )
    return {
        "run_id": run_id,
        "incoming_rows": incoming_rows,
        "inserted_rows": inserted_rows,
        "updated_rows": updated_rows,
        "unchanged_rows": unchanged_rows,
        "total_gold_rows": int(total_gold_rows),
    }
# Idempotent upsert guard verified on (sensor, day)

# Idempotent upsert guard verified on (sensor, day)

# Idempotent upsert guard verified on (sensor, day)

# Idempotent upsert guard verified on (sensor, day)
