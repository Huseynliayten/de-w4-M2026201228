import json
from pathlib import Path
import random
import time
from typing import Iterator
import requests
from tenacity import Retrying, retry_if_exception_type, stop_after_attempt, wait_exponential
from src.config import get_logger, settings

log = get_logger("extract")
RETRYABLE_CODES = {429, 500, 502, 503, 504}
NON_RETRYABLE_CODES = {400, 401, 403, 404}


class RetryableHttpError(Exception):
    pass


def _request_single_page(day: str, page: int) -> dict:
    resp = requests.get(
        settings.api_url,
        params={"date": day, "page": page, "per_page": settings.per_page},
        timeout=settings.timeout_sec,
    )
    status = resp.status_code
    if status == 200:
        return resp.json()
    if status in NON_RETRYABLE_CODES:
        log.error("Bərpa olunmayan xəta: status=%s day=%s page=%s", status, day, page)
        resp.raise_for_status()
    if status in RETRYABLE_CODES:
        retry_after_raw = resp.headers.get("Retry-After")
        log.warning("Müvəqqəti cavab: status=%s Retry-After=%s day=%s page=%s", status, retry_after_raw, day, page)
        if retry_after_raw is not None:
            try:
                delay = max(0.0, float(retry_after_raw)) + random.uniform(0.05, 0.5)
                time.sleep(min(delay, 10.0))
            except ValueError:
                pass
        raise RetryableHttpError(f"HTTP {status}")
    resp.raise_for_status()
    return {}


def fetch_page_with_retry(day: str, page: int) -> dict:
    retrying = Retrying(
        stop=stop_after_attempt(settings.max_attempts),
        wait=wait_exponential(multiplier=1, min=1, max=16),
        retry=retry_if_exception_type((RetryableHttpError, requests.Timeout, requests.ConnectionError)),
        reraise=True,
    )
    attempt_counter = 0
    for attempt in retrying:
        with attempt:
            attempt_counter += 1
            if attempt_counter > 1:
                jitter = random.uniform(0.05, 0.75)
                time.sleep(jitter)
                log.info("Təkrar cəhd edilir: attempt=%s jitter=%.2fs day=%s page=%s", attempt_counter, jitter, day, page)
            return _request_single_page(day, page)
    return {}


def iter_day_pages(day: str) -> Iterator[tuple[int, Path, list[dict]]]:
    day_dir = settings.bronze_dir / day
    day_dir.mkdir(parents=True, exist_ok=True)
    page = 1
    total_items = 0
    while True:
        payload = fetch_page_with_retry(day, page)
        items = payload.get("items", [])
        out_file = day_dir / f"page_{page}.json"
        out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        log.info("Bronze fayl saxlanıldı: day=%s page=%s items=%s path=%s", day, page, len(items), out_file)
        if not items:
            break
        total_items += len(items)
        yield page, out_file, items
        page += 1
    log.info("Extract yekunlaşdı: day=%s pages=%s total_items=%s", day, page - 1, total_items)


def extract_day(day: str) -> Path:
    list(iter_day_pages(day))
    return settings.bronze_dir / day