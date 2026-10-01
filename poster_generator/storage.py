from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .market import MarketData

SCHEMA = """
CREATE TABLE IF NOT EXISTS daily_market_data (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    market_date TEXT NOT NULL UNIQUE,
    nepse_index REAL NOT NULL,
    index_change REAL NOT NULL,
    index_change_percent REAL NOT NULL,
    total_turnover REAL NOT NULL,
    total_traded_shares INTEGER,
    total_transactions INTEGER,
    traded_companies INTEGER,
    top_gainer_symbol TEXT NOT NULL,
    top_gainer_name TEXT NOT NULL,
    top_gainer_ltp REAL NOT NULL,
    top_gainer_percent REAL NOT NULL,
    top_loser_symbol TEXT NOT NULL,
    top_loser_name TEXT NOT NULL,
    top_loser_ltp REAL NOT NULL,
    top_loser_percent REAL NOT NULL,
    source TEXT NOT NULL,
    source_url TEXT NOT NULL,
    generated_at TEXT NOT NULL,
    poster_path TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status = 'generated')
)
"""


@contextmanager
def connect(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=30, isolation_level=None)
    try:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute(SCHEMA)
        yield db
    except Exception:
        if db.in_transaction:
            db.rollback()
        raise
    finally:
        db.close()


def already_generated(path: Path, market_date: str) -> bool:
    with connect(path) as db:
        row = db.execute("SELECT 1 FROM daily_market_data WHERE market_date=? AND status='generated'", (market_date,)).fetchone()
        return row is not None


def insert_generated(db: sqlite3.Connection, data: MarketData, poster_path: Path) -> None:
    value = data.as_json()
    gainer, loser = value["top_gainer"], value["top_loser"]
    db.execute(
        """INSERT INTO daily_market_data (
            market_date, nepse_index, index_change, index_change_percent, total_turnover,
            total_traded_shares, total_transactions, traded_companies,
            top_gainer_symbol, top_gainer_name, top_gainer_ltp, top_gainer_percent,
            top_loser_symbol, top_loser_name, top_loser_ltp, top_loser_percent,
            source, source_url, generated_at, poster_path, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'generated')""",
        (value["market_date"], value["nepse_index"], value["index_change"], value["index_change_percent"], value["total_turnover"], value["total_traded_shares"], value["total_transactions"], value["traded_companies"], gainer["symbol"], gainer["name"], gainer["ltp"], gainer["percent_change"], loser["symbol"], loser["name"], loser["ltp"], loser["percent_change"], value["source"], value["source_url"], value["generated_at"], str(poster_path)),
    )


def write_json(path: Path, data: MarketData) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data.as_json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
