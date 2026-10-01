from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import requests

from .config import Config

LOGGER = logging.getLogger(__name__)
INVALID_INSTRUMENT_WORDS = ("index", "mutual fund", "debenture", "bond", "promoter share")


class MarketDataError(RuntimeError):
    pass


@dataclass(frozen=True)
class Mover:
    symbol: str
    name: str
    ltp: Decimal
    percent_change: Decimal


@dataclass(frozen=True)
class MarketData:
    market_date: date
    nepse_index: Decimal
    index_change: Decimal
    index_change_percent: Decimal
    total_turnover: Decimal
    total_traded_shares: int | None
    total_transactions: int | None
    traded_companies: int
    top_gainer: Mover
    top_loser: Mover
    source: str
    source_url: str
    generated_at: datetime

    def as_json(self) -> dict[str, Any]:
        result = asdict(self)
        result["market_date"] = self.market_date.isoformat()
        result["generated_at"] = self.generated_at.isoformat()
        for key in ("nepse_index", "index_change", "index_change_percent", "total_turnover"):
            result[key] = float(result[key])
        for name in ("top_gainer", "top_loser"):
            result[name]["ltp"] = float(result[name]["ltp"])
            result[name]["percent_change"] = float(result[name]["percent_change"])
        return result


def _decimal(value: Any, label: str) -> Decimal:
    if value is None or isinstance(value, bool):
        raise MarketDataError(f"Missing {label}.")
    try:
        number = Decimal(str(value).replace(",", "").replace("%", "").strip())
    except (InvalidOperation, ValueError) as exc:
        raise MarketDataError(f"Invalid {label}.") from exc
    if not number.is_finite():
        raise MarketDataError(f"Non-finite {label}.")
    return number


def _request_json(session: requests.Session, url: str, config: Config, *, headers: dict[str, str] | None = None, data: dict[str, Any] | None = None) -> Any:
    last_error: Exception | None = None
    for attempt in range(1, config.retries + 1):
        try:
            response = session.post(url, data=data, headers=headers, timeout=15) if data is not None else session.get(url, headers=headers, timeout=15)
            LOGGER.info("source request status=%s url=%s attempt=%s", response.status_code, url, attempt)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            LOGGER.warning("source request failed attempt=%s/%s url=%s error=%s", attempt, config.retries, url, exc)
            if attempt < config.retries:
                time.sleep(config.retry_delay * attempt)
    raise MarketDataError(f"Source request failed after {config.retries} attempts: {last_error}")


def _records(value: Any):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _records(child)
    elif isinstance(value, list):
        for child in value:
            yield from _records(child)


def _key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def _field(records: list[dict[str, Any]], aliases: tuple[str, ...], *, required: bool = True) -> Decimal | None:
    names = {_key(alias) for alias in aliases}
    for record in records:
        for name, value in record.items():
            if _key(name) in names and value not in (None, ""):
                try:
                    return _decimal(value, aliases[0])
                except MarketDataError:
                    continue
    if required:
        raise MarketDataError(f"Official NEPSE response is missing {aliases[0]}.")
    return None


def _official_values(config: Config) -> tuple[Decimal, Decimal, Decimal, Decimal, int | None, int | None]:
    if config.data_source not in {"nepse", "official"}:
        raise MarketDataError("DATA_SOURCE must be 'nepse' or 'official'; no unverified parser is enabled.")
    if not config.nepse_api_token:
        raise MarketDataError("NEPSE_API_TOKEN is not configured; official close data cannot be verified.")
    headers = {
        "Accept": "application/json",
        "Authorization": config.nepse_api_token if config.nepse_api_token.lower().startswith("bearer ") else f"Bearer {config.nepse_api_token}",
        "Referer": "https://www.nepalstock.com.np/",
        "User-Agent": "ShareMarketAnalysisHub/1.0 (daily verified market poster)",
    }
    base = config.nepse_api_base_url.rstrip("/") + "/"
    session = requests.Session()
    summary = _request_json(session, base + "nots/market-summary/", config, headers=headers)
    indices = _request_json(session, base + "nots/nepse-index", config, headers=headers)
    nepse_record = None
    for record in _records(indices):
        if any(_key(value) in {"nepse", "nepseindex"} for name, value in record.items() if _key(name) in {"index", "indexname", "name", "symbol", "subindex"}):
            nepse_record = record
            break
    if nepse_record is None:
        raise MarketDataError("Official NEPSE response has no explicitly named NEPSE index record.")
    index = _field([nepse_record], ("currentValue", "currentIndex", "indexValue", "value", "close"))
    change = _field([nepse_record], ("change", "netChange", "absoluteChange", "changeValue"))
    percent = _field([nepse_record], ("percentageChange", "percentChange", "changePercent"))
    summary_records = list(_records(summary))
    turnover = _field(summary_records, ("totalTurnover", "turnover", "totalValueTraded"))
    shares = _field(summary_records, ("totalTradedShares", "totalVolume", "volume", "tradedShares"), required=False)
    transactions = _field(summary_records, ("totalTransactions", "transactions", "totalTrades"), required=False)
    if index is None or change is None or percent is None or turnover is None:
        raise MarketDataError("Official NEPSE response is incomplete.")
    return index, change, percent, turnover, int(shares) if shares is not None else None, int(transactions) if transactions is not None else None


def _merolagani_stocks(config: Config) -> tuple[list[dict[str, Any]], datetime]:
    source_url = config.source_url
    session = requests.Session()
    headers = {"Accept": "application/json, text/plain, */*", "Referer": f"{source_url}/LatestMarket.aspx", "User-Agent": "ShareMarketAnalysisHub/1.0 (verified daily market poster)"}
    negotiate_url = source_url + "/signalr/negotiate?" + urlencode({"clientProtocol": "1.5", "connectionData": json.dumps([{"name": "stockTickerHub"}], separators=(",", ":"))})
    negotiation = _request_json(session, negotiate_url, config, headers=headers)
    token = negotiation.get("ConnectionToken") if isinstance(negotiation, dict) else None
    if not token:
        raise MarketDataError("Configured market source did not return a market-data connection token.")
    hubs = json.dumps([{"name": "stockTickerHub"}], separators=(",", ":"))
    params = urlencode({"transport": "longPolling", "clientProtocol": "1.5", "connectionToken": token, "connectionData": hubs})
    payload = _request_json(session, f"{source_url}/signalr/send?{params}", config, headers=headers, data={"data": json.dumps({"H": "stockTickerHub", "M": "GetAllStocks", "A": [], "I": "0"}, separators=(",", ":"))})
    stocks = payload.get("R", {}).get("Stocks") if isinstance(payload, dict) else None
    if not isinstance(stocks, dict) or not stocks:
        raise MarketDataError("Configured market source returned no security quote records.")
    zone = ZoneInfo("Asia/Kathmandu")
    valid: list[dict[str, Any]] = []
    timestamps: list[datetime] = []
    for stock in stocks.values():
        if not isinstance(stock, dict):
            continue
        symbol = str(stock.get("s") or "").strip().upper()
        name = str(stock.get("n") or "").strip()
        if not re.fullmatch(r"[A-Z][A-Z0-9&.-]{1,14}", symbol) or not name or any(word in name.lower() for word in INVALID_INSTRUMENT_WORDS):
            continue
        try:
            ltp = _decimal(stock.get("lp"), "security LTP")
            pct = _decimal(stock.get("pc"), "security percentage change")
            timestamp = datetime.strptime(str(stock.get("d")), "%Y/%m/%d %H:%M:%S").replace(tzinfo=zone)
        except (MarketDataError, ValueError):
            continue
        if ltp <= 0 or not Decimal("-100") <= pct <= Decimal("1000"):
            continue
        valid.append({"symbol": symbol, "name": name, "ltp": ltp, "percent": pct})
        timestamps.append(timestamp)
    if not valid or not timestamps:
        raise MarketDataError("Market source contained no valid company quotes.")
    newest = max(timestamps)
    valid = [stock for stock, timestamp in zip(valid, timestamps) if timestamp.date() == newest.date()]
    return valid, newest


def fetch_market_data(config: Config, now: datetime) -> MarketData:
    if now.tzinfo is None:
        raise MarketDataError("Current time must be timezone-aware.")
    market_now = now.astimezone(config.timezone)
    if market_now.strftime("%H:%M") < config.run_at:
        raise MarketDataError(f"Market close verification runs at or after {config.run_at} {config.timezone.key}.")
    if market_now.weekday() in (4, 5):
        raise MarketDataError("Nepal Stock Exchange is closed on Friday and Saturday.")

    # Query both independent feeds even if one fails; publishing requires both verified datasets.
    mover_result = None
    official_result = None
    errors = []
    try:
        mover_result = _merolagani_stocks(config)
    except MarketDataError as exc:
        errors.append(f"Merolagani quotes: {exc}")
        LOGGER.error("primary security-quote source failed: %s", exc)
    try:
        official_result = _official_values(config)
    except MarketDataError as exc:
        errors.append(f"Official NEPSE summary: {exc}")
        LOGGER.error("official summary source failed: %s", exc)
    if errors:
        raise MarketDataError("Required verified source data unavailable: " + " | ".join(errors))
    stocks, quotes_time = mover_result
    index, change, percent, turnover, shares, transactions = official_result
    if quotes_time.date() != market_now.date():
        raise MarketDataError(f"Latest quote date {quotes_time.date()} is not today's Nepal date {market_now.date()}.")
    if index <= 0 or turnover < 0 or not Decimal("-100") <= percent <= Decimal("100"):
        raise MarketDataError("Official NEPSE index, turnover, or percentage failed range validation.")
    positive = [stock for stock in stocks if stock["percent"] > 0]
    negative = [stock for stock in stocks if stock["percent"] < 0]
    if not positive or not negative:
        raise MarketDataError("Dated security quotes do not contain both gainers and losers.")
    gainer_raw = sorted(positive, key=lambda stock: (-stock["percent"], stock["symbol"]))[0]
    loser_raw = sorted(negative, key=lambda stock: (stock["percent"], stock["symbol"]))[0]
    gainer = Mover(gainer_raw["symbol"], gainer_raw["name"], gainer_raw["ltp"], gainer_raw["percent"])
    loser = Mover(loser_raw["symbol"], loser_raw["name"], loser_raw["ltp"], loser_raw["percent"])
    data = MarketData(
        market_date=market_now.date(), nepse_index=index, index_change=change,
        index_change_percent=percent, total_turnover=turnover,
        total_traded_shares=shares, total_transactions=transactions,
        traded_companies=len({stock["symbol"] for stock in stocks}),
        top_gainer=gainer, top_loser=loser,
        source="Nepal Stock Exchange official API + Merolagani security quotes",
        source_url=f"{config.nepse_api_base_url} ; {config.source_url}/LatestMarket.aspx",
        generated_at=market_now,
    )
    validate_market_data(data, market_now.date())
    return data


def validate_market_data(data: MarketData, expected_date: date) -> None:
    if data.market_date != expected_date:
        raise MarketDataError("Market date does not match the current Nepal trading date.")
    if data.nepse_index <= 0 or data.total_turnover < 0:
        raise MarketDataError("NEPSE index or turnover is invalid.")
    if not data.top_gainer.symbol or not data.top_loser.symbol:
        raise MarketDataError("Top gainer or loser is missing.")
    if data.top_gainer.ltp <= 0 or data.top_loser.ltp <= 0:
        raise MarketDataError("A top-mover LTP is invalid.")
    if data.top_gainer.percent_change <= 0 or data.top_loser.percent_change >= 0:
        raise MarketDataError("Top-mover percentages do not represent a gain and a loss.")
    for value in (data.index_change, data.index_change_percent, data.top_gainer.percent_change, data.top_loser.percent_change):
        if not value.is_finite():
            raise MarketDataError("A market percentage or change is not finite.")
