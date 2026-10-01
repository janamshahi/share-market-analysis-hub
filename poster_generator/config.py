from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Config:
    timezone: ZoneInfo
    run_at: str
    data_source: str
    source_url: str
    database_path: Path
    poster_dir: Path
    daily_dir: Path
    caption_dir: Path
    log_path: Path
    nepse_api_base_url: str
    nepse_api_token: str
    retries: int
    retry_delay: float


def _path_env(name: str, default: str) -> Path:
    value = Path(os.getenv(name, default))
    return value if value.is_absolute() else ROOT / value


def get_config() -> Config:
    timezone_name = os.getenv("TIMEZONE", "Asia/Kathmandu")
    try:
        zone = ZoneInfo(timezone_name)
    except Exception as exc:
        raise ValueError(f"Invalid TIMEZONE: {timezone_name}") from exc
    return Config(
        timezone=zone,
        run_at=os.getenv("RUN_AT", "15:15"),
        data_source=os.getenv("DATA_SOURCE", "nepse").strip().lower(),
        source_url=os.getenv("SOURCE_URL", "https://merolagani.com").rstrip("/"),
        database_path=_path_env("DATABASE_PATH", "data/nepse_market.sqlite3"),
        poster_dir=_path_env("POSTER_OUTPUT_DIR", "posters"),
        daily_dir=_path_env("DAILY_DATA_DIR", "data/daily"),
        caption_dir=_path_env("CAPTION_OUTPUT_DIR", "captions"),
        log_path=_path_env("LOG_FILE", "logs/nepse_poster.log"),
        nepse_api_base_url=os.getenv("NEPSE_API_BASE_URL", "https://www.nepalstock.com.np/api/"),
        nepse_api_token=os.getenv("NEPSE_API_TOKEN", "").strip(),
        retries=max(1, int(os.getenv("RETRIES", "3"))),
        retry_delay=max(0.0, float(os.getenv("RETRY_DELAY_SECONDS", "2"))),
    )
