import json
from pathlib import Path
import pandas as pd
from src.config import get_logger, settings

log = get_logger("transform")


def build_silver_and_gold(day: str) -> tuple[Path, pd.DataFrame]:
    bronze_day_dir = settings.bronze_dir / day
    page_files = sorted(bronze_day_dir.glob("page_*.json"))
    if not page_files:
        raise FileNotFoundError(f"Bronze qovluğunda səhifə tapılmadı: {bronze_day_dir}")

    rows: list[dict] = []
    for pf in page_files:
        content = json.loads(pf.read_text(encoding="utf-8"))
        for item in content.get("items", []):
            row = dict(item)
            row["day"] = day
            rows.append(row)

    in_count = len(rows)
    if in_count == 0:
        raise ValueError(f"Giriş ölçmə sətirləri boşdur: day={day}")

    df = pd.DataFrame(rows)
    df["sensor"] = df["sensor"].astype(str).str.strip()
    df["city"] = df["city"].astype(str).str.strip()
    df["ts"] = pd.to_datetime(df["ts"], errors="raise")
    df["temp_c"] = pd.to_numeric(df["temp_c"], errors="raise")
    df["pm25"] = pd.to_numeric(df["pm25"], errors="raise")
    df["day"] = df["day"].astype(str)

    df = df.dropna(subset=["sensor", "city", "ts", "temp_c", "pm25"])
    df = df[df["pm25"] >= 0.0]
    df = df.drop_duplicates(subset=["sensor", "ts"]).sort_values(["sensor", "ts"]).reset_index(drop=True)

    if df.empty:
        raise ValueError(f"Təmizləmədən sonra sətir qalmadı: day={day}")

    settings.silver_dir.mkdir(parents=True, exist_ok=True)
    silver_path = settings.silver_dir / f"readings_{day}.parquet"
    df.to_parquet(silver_path, index=False)

    df["pm25_over_35"] = (df["pm25"] > 35.0).astype(int)
    gold_df = (
        df.groupby(["sensor", "day"], as_index=False)
        .agg(
            city=("city", "first"),
            avg_temp_c=("temp_c", "mean"),
            max_pm25=("pm25", "max"),
            exceed_35_hours=("pm25_over_35", "sum"),
            hours_count=("ts", "count"),
        )
    )
    gold_df["avg_temp_c"] = gold_df["avg_temp_c"].round(2)
    gold_df["max_pm25"] = gold_df["max_pm25"].round(2)

    dropped_count = in_count - len(df)
    log.info(
        "Transform yekunlaşdı: day=%s in=%s silver=%s dropped=%s gold_rows=%s",
        day,
        in_count,
        len(df),
        dropped_count,
        len(gold_df),
    )
    return silver_path, gold_df