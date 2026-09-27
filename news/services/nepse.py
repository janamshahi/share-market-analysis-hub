import json
import re
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from news.models import MarketHistory, MarketSummary


SOURCE_NAME = 'Nepal Stock Exchange API'
REQUEST_TIMEOUT = 8


class NepseFeedError(Exception):
    """Raised when the official NEPSE market feed is unavailable or invalid."""


def _request_json(path):
    if not settings.NEPSE_API_TOKEN:
        raise NepseFeedError('Set NEPSE_API_TOKEN to enable the official NEPSE data feed.')

    base_url = settings.NEPSE_API_BASE_URL.rstrip('/') + '/'
    token = settings.NEPSE_API_TOKEN.strip()
    authorization = token if token.lower().startswith('bearer ') else f'Bearer {token}'
    authorization = token if token.lower().startswith('bearer ') else 'Bearer ' + token
    request = Request(
        base_url + path.lstrip('/'),
        headers={
            'Accept': 'application/json',
            'Authorization': authorization,
            'Referer': 'https://www.nepalstock.com.np/',
            'User-Agent': 'ShareMarketAnalysisHub/1.0',
        },
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return json.loads(response.read().decode('utf-8'))
    except HTTPError as exc:
        raise NepseFeedError(f'Official NEPSE endpoint returned HTTP {exc.code}.') from exc
    except (URLError, TimeoutError, OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise NepseFeedError(f'Could not read a valid response from the official NEPSE feed: {exc}.') from exc


def _records(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _records(child)
    elif isinstance(value, list):
        for child in value:
            yield from _records(child)


def _normalize_key(value):
    return re.sub(r'[^a-z0-9]', '', str(value).lower())


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        return Decimal(str(value).replace(',', '').replace('%', '').strip())
    except (InvalidOperation, ValueError):
        return None


def _value(records, aliases):
    aliases = {_normalize_key(alias) for alias in aliases}
    for record in records:
        for key, value in record.items():
            if _normalize_key(key) in aliases:
                number = _number(value)
                if number is not None:
                    return number
    return None


def _index_record(payload, names):
    name_keys = {'index', 'indexname', 'name', 'symbol', 'subindex'}
    for record in _records(payload):
        for key, value in record.items():
            if _normalize_key(key) in name_keys and str(value).strip().lower() in names:
                return [record]
    return []


def _extract_market_data(summary_payload, index_payload):
    summary_records = list(_records(summary_payload))
    nepse_records = _index_record(index_payload, {'nepse', 'nepse index'})
    if not nepse_records:
        nepse_records = list(_records(index_payload))
    sensitive_records = _index_record(index_payload, {'sensitive', 'sensitive index'})

    nepse_index = _value(nepse_records, ('currentValue', 'currentIndex', 'indexValue', 'nepseIndex', 'value', 'close'))
    if nepse_index is None:
        nepse_index = _value(summary_records, ('nepseIndex', 'currentIndex', 'indexValue'))
    if nepse_index is None:
        raise NepseFeedError('The official response did not contain a NEPSE index value.')

    sensitive_index = _value(sensitive_records, ('currentValue', 'currentIndex', 'indexValue', 'value', 'close'))
    summary = {
        'nepse_index': nepse_index,
        'nepse_change': _value(nepse_records, ('change', 'netChange', 'absoluteChange', 'changeValue')) or Decimal('0'),
        'nepse_percentage': _value(nepse_records, ('percentageChange', 'percentChange', 'changePercent')) or Decimal('0'),
        'sensitive_index': sensitive_index or Decimal('0'),
        'sensitive_change': _value(sensitive_records, ('change', 'netChange', 'absoluteChange', 'changeValue')) or Decimal('0'),
        'sensitive_percentage': _value(sensitive_records, ('percentageChange', 'percentChange', 'changePercent')) or Decimal('0'),
        'turnover': _value(summary_records, ('totalTurnover', 'turnover', 'totalValueTraded')) or Decimal('0'),
        'transactions': int(_value(summary_records, ('totalTransactions', 'transactions', 'totalTrades')) or 0),
        'volume': int(_value(summary_records, ('totalTradedShares', 'totalVolume', 'volume', 'tradedShares')) or 0),
        'market_cap': _value(summary_records, ('totalMarketCap', 'marketCapitalization', 'marketCap')) or Decimal('0'),
        'date': timezone.now(),
        'source': SOURCE_NAME,
    }
    return summary


@transaction.atomic
def refresh_market_data():
    """Fetch verified official data and persist a new summary and chart point."""
    summary_payload = _request_json('nots/market-summary/')
    index_payload = _request_json('nots/nepse-index')
    values = _extract_market_data(summary_payload, index_payload)
    summary = MarketSummary.objects.create(**values)
    MarketHistory.objects.create(
        date=summary.date,
        nepse_value=summary.nepse_index,
        nepse_change=summary.nepse_change,
        nepse_percentage=summary.nepse_percentage,
        turnover=summary.turnover,
        volume=summary.volume,
        transactions=summary.transactions,
        source=SOURCE_NAME,
    )
    return summary
