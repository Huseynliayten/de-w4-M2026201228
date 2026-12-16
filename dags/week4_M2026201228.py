from datetime import datetime, timedelta
from airflow.sdk import dag, task
from src.config import get_logger
from src.extract import extract_day
from src.load import upsert_gold
from src.transform import build_silver_and_gold

log = get_logger("dag_week4_M2026201228")


@dag(
    dag_id="week4_M2026201228",
    schedule="@daily",
    start_date=datetime(2026, 11, 1),
    catchup=False,
    default_args={
        "retries": 3,
        "retry_delay": timedelta(seconds=15),
    },
    tags=["week4", "M2026201228"],
)
def week4_M2026201228_dag():
    @task
    def extract(ds: str | None = None) -> str:
        assert ds is not None
        extract_day(ds)
        return ds

    @task
    def transform(day: str) -> str:
        silver_path, _ = build_silver_and_gold(day)
        return str(silver_path)

    @task
    def load(silver_path: str, ds: str | None = None) -> dict[str, int | str]:
        assert ds is not None
        _, gold_df = build_silver_and_gold(ds)
        return upsert_gold(gold_df, expected_day=ds)

    load(transform(extract()))


dag_app = week4_M2026201228_dag()
