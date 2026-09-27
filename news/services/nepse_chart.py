import json
import math
from datetime import datetime, timedelta, timezone as datetime_timezone
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.cache import cache
from django.utils import timezone


SOURCE_NAME = 'Merolagani'
SOURCE_URL = 'https://www.merolagani.com/indices.aspx'
CHART_API_URL = 'https://www.merolagani.com/handlers/TechnicalChartHandler.ashx'
REQUEST_TIMEOUT = 10
PERIOD_DAYS = {
    '1d': 1,
    '1w': 7,
    '1m': 30,
    '3m': 90,
    '6m': 180,
    '1y': 365,
}


class NepseChartError(Exception):
    """Raised when the external NEPSE chart feed is unavailable or invalid."""


def _extract_close_points(payload):
    if not isinstance(payload, dict):
        raise NepseChartError('Merolagani returned an invalid chart response.')

    if payload.get('s') == 'no_data':
        return []
    if payload.get('s') != 'ok':
        raise NepseChartError('Merolagani did not return chart data.')

    timestamps = payload.get('t')
    closing_values = payload.get('c')
    if not isinstance(timestamps, list) or not isinstance(closing_values, list):
        raise NepseChartError('Merolagani returned an invalid chart response.')
    if len(timestamps) != len(closing_values):
        raise NepseChartError('Merolagani returned misaligned chart data.')

    points = []
    for timestamp, closing_value in zip(timestamps, closing_values):
        try:
            point_time = int(timestamp)
            close = Decimal(str(closing_value))
        except (TypeError, ValueError, InvalidOperation) as exc:
            raise NepseChartError('Merolagani returned invalid chart values.') from exc
        if point_time <= 0 or not close.is_finite() or not math.isfinite(float(close)):
            raise NepseChartError('Merolagani returned invalid chart values.')
        points.append({'time': point_time, 'close': float(close)})

    return points


def _request_chart_history(period):
    now = timezone.now()
    range_end = int(now.timestamp())
    range_start = int((now - timedelta(days=PERIOD_DAYS[period] + 2)).timestamp())
    params = urlencode({
        'type': 'get_advanced_chart',
        'symbol': 'NEPSE',
        'resolution': '1D',
        'rangeStartDate': range_start,
        'rangeEndDate': range_end,
        'from': '',
        'isAdjust': 1,
        'currencyCode': 'NPR',
    })
    request = Request(
        f'{CHART_API_URL}?{params}',
        headers={
            'Accept': 'application/json, text/plain, */*',
            'Referer': SOURCE_URL,
            'User-Agent': 'ShareMarketAnalysisHub/1.0',
        },
    )
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            payload = json.loads(response.read().decode('utf-8'))
    except HTTPError as exc:
        raise NepseChartError(f'Merolagani chart API returned HTTP {exc.code}.') from exc
    except (URLError, TimeoutError, OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise NepseChartError(f'Could not read a valid Merolagani chart response: {exc}.') from exc
    return _extract_close_points(payload)


def get_nepse_chart_data(period='6m'):
    if period not in PERIOD_DAYS:
        raise ValueError('Unsupported NEPSE chart period.')
    return cache.get_or_set(
        f'nepse-chart:{period}',
        lambda: _request_chart_history(period),
        timeout=300,
    )


def sync_nepse_chart_history(period='6m'):
    """Import sourced index closes so the homepage chart reads from MarketHistory."""
    from news.models import MarketHistory

    points = get_nepse_chart_data(period)
    previous_close = None
    for point in points:
        close = Decimal(str(point['close']))
        change = close - previous_close if previous_close is not None else None
        percentage = (
            change / previous_close * Decimal('100')
            if change is not None and previous_close
            else None
        )
        point_date = datetime.fromtimestamp(
            point['time'],
            tz=datetime_timezone.utc,
        )
        MarketHistory.objects.update_or_create(
            date=point_date,
            source=SOURCE_NAME,
            defaults={
                'nepse_value': close,
                'nepse_change': change,
                'nepse_percentage': percentage,
                'turnover': None,
                'volume': None,
                'transactions': None,
            },
        )
        previous_close = close
