from dataclasses import dataclass
import logging
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    student_id: str = os.getenv("STUDENT_ID", "M2026201228")
    api_url: str = os.getenv("API_URL", "http://localhost:8000/v1/readings")
    per_page: int = int(os.getenv("PER_PAGE", "20"))
    timeout_sec: int = int(os.getenv("TIMEOUT_SEC", "15"))
    max_attempts: int = int(os.getenv("MAX_ATTEMPTS", "6"))
    bronze_dir: Path = Path(os.getenv("BRONZE_DIR", BASE_DIR / "data" / "bronze"))
    silver_dir: Path = Path(os.getenv("SILVER_DIR", BASE_DIR / "data" / "silver"))
    gold_db_path: Path = Path(os.getenv("GOLD_DB_PATH", BASE_DIR / "data" / "gold.duckdb"))
    log_path: Path = Path(os.getenv("LOG_PATH", BASE_DIR / "logs" / "pipeline.log"))


settings = Settings()


def get_logger(name: str = "week4_pipeline") -> logging.Logger:
    settings.log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")

    file_handler = logging.FileHandler(settings.log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger