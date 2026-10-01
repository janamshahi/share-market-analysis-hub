from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .caption import make_caption
from .config import ROOT, get_config
from .market import MarketDataError, fetch_market_data
from .renderer import generate_poster
from .storage import already_generated, connect, insert_generated, write_json


def _logging_setup(log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s", handlers=[logging.FileHandler(log_path, encoding="utf-8"), logging.StreamHandler(sys.stdout)])


def _error_report(date_text: str, error: Exception) -> Path:
    path = ROOT / "logs" / "errors" / f"{date_text}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"market_date": date_text, "status": "error", "error": str(error), "generated_at": datetime.now(ZoneInfo("Asia/Kathmandu")).isoformat()}, indent=2) + "\n", encoding="utf-8")
    return path


def run() -> int:
    parser = argparse.ArgumentParser(description="Generate a verified daily NEPSE Facebook poster.")
    parser.add_argument("--check", action="store_true", help="Check market eligibility and duplicate status without fetching data.")
    args = parser.parse_args()
    config = get_config()
    _logging_setup(config.log_path)
    logger = logging.getLogger("poster_generator")
    now = datetime.now(config.timezone)
    date_text = now.date().isoformat()
    logger.info("execution started Nepal market_date=%s timezone=%s", date_text, config.timezone.key)
    try:
        if args.check:
            if now.strftime("%H:%M") < config.run_at or now.weekday() in (4, 5):
                logger.info("market not eligible for generation")
                return 0
            if already_generated(config.database_path, date_text):
                logger.info("duplicate skipped market_date=%s", date_text)
                return 0
            logger.info("generation is eligible")
            return 0
        if already_generated(config.database_path, date_text):
            logger.info("duplicate skipped market_date=%s", date_text)
            return 0
        data = fetch_market_data(config, now)
        logger.info("validation passed index=%s gainer=%s loser=%s source=%s", data.nepse_index, data.top_gainer.symbol, data.top_loser.symbol, data.source)
        poster_path = config.poster_dir / f"{data.market_date:%Y}" / f"{data.market_date:%m}" / f"NEPSE_Daily_Update_{date_text}.png"
        json_path = config.daily_dir / f"{date_text}.json"
        caption_path = config.caption_dir / f"NEPSE_Daily_Update_{date_text}.txt"
        poster_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        caption_path.parent.mkdir(parents=True, exist_ok=True)
        with connect(config.database_path) as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM daily_market_data WHERE market_date=?", (date_text,)).fetchone():
                db.rollback()
                logger.info("duplicate skipped market_date=%s", date_text)
                return 0
            with tempfile.TemporaryDirectory(dir=poster_path.parent) as temp_dir:
                temp = Path(temp_dir)
                temp_poster = temp / poster_path.name
                temp_json = temp / json_path.name
                temp_caption = temp / caption_path.name
                generate_poster(data, temp_poster)
                write_json(temp_json, data)
                temp_caption.write_text(make_caption(data), encoding="utf-8")
                insert_generated(db, data, poster_path)
                os.replace(temp_poster, poster_path)
                os.replace(temp_json, json_path)
                os.replace(temp_caption, caption_path)
                db.commit()
        logger.info("poster_path=%s caption_path=%s", poster_path, caption_path)
        return 0
    except Exception as exc:
        logger.exception("generation failed market_date=%s", date_text)
        report = _error_report(date_text, exc)
        logger.error("error_report=%s; no poster was created", report)
        return 1


if __name__ == "__main__":
    raise SystemExit(run())
