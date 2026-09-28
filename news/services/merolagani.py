import json
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.cache import cache
from django.utils import timezone


SOURCE_NAME = 'Merolagani'
SOURCE_URL = 'https://merolagani.com'
IMAGE_BASE_URL = 'https://images.merolagani.com/'
REQUEST_TIMEOUT = 12
TOP_MOVERS_CACHE_SECONDS = 60
LATEST_NEWS_CACHE_SECONDS = 180
LATEST_NEWS_LIMIT = 8
SIGNALR_BASE_URL = 'https://merolagani.com/signalr/'
SIGNALR_HUBS = json.dumps([{'name': 'stockTickerHub'}], separators=(',', ':'))
NEWS_API_URL = f'{SOURCE_URL}/handlers/webrequesthandler.ashx'


class MerolaganiFeedError(Exception):
    """Raised when Merolagani's market or news feed is unavailable or invalid."""


class _HTMLTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def text(self):
        return ' '.join(' '.join(self.parts).split())


def _plain_text(value):
    parser = _HTMLTextExtractor()
    parser.feed(str(value or ''))
    parser.close()
    return re.sub(r'\s+([.,;:!?])', r'\1', parser.text())


def _request_json(url, *, referer, data=None):
    headers = {
        'Accept': 'application/json, text/plain, */*',
        'Referer': referer,
        'User-Agent': 'ShareMarketAnalysisHub/1.0',
    }
    body = None
    if data is not None:
        headers['Content-Type'] = 'application/x-www-form-urlencoded'
        body = urlencode({'data': json.dumps(data, separators=(',', ':'))}).encode('utf-8')
    request = Request(url, data=body, headers=headers)
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return json.loads(response.read().decode('utf-8'))
    except HTTPError as exc:
        raise MerolaganiFeedError(f'Merolagani returned HTTP {exc.code}.') from exc
    except (URLError, TimeoutError, OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise MerolaganiFeedError(f'Could not read a valid Merolagani response: {exc}.') from exc


def _number(value, field_name):
    if value is None or isinstance(value, bool):
        raise MerolaganiFeedError(f'Merolagani omitted the {field_name} value.')
    try:
        number = Decimal(str(value).replace(',', '').replace('%', '').strip())
    except (InvalidOperation, ValueError) as exc:
        raise MerolaganiFeedError(
            f'Merolagani returned an invalid {field_name} value.'
        ) from exc
    if not number.is_finite():
        raise MerolaganiFeedError(f'Merolagani returned an invalid {field_name} value.')
    return number


def _market_datetime(value):
    try:
        parsed = datetime.strptime(value, '%Y/%m/%d %H:%M:%S')
    except (TypeError, ValueError) as exc:
        raise MerolaganiFeedError('Merolagani returned an invalid market update date.') from exc
    return timezone.make_aware(parsed, timezone.get_current_timezone())


def _request_stock_snapshot():
    negotiate_url = f'{SIGNALR_BASE_URL}negotiate'
    negotiate = _request_json(
        f'{negotiate_url}?{urlencode({"clientProtocol": "1.5", "connectionData": SIGNALR_HUBS})}',
        referer=f'{SOURCE_URL}/LatestMarket.aspx',
    )
    connection_token = negotiate.get('ConnectionToken') if isinstance(negotiate, dict) else None
    if not connection_token:
        raise MerolaganiFeedError('Merolagani did not provide a live market connection.')

    params = urlencode({
        'transport': 'longPolling',
        'clientProtocol': '1.5',
        'connectionToken': connection_token,
        'connectionData': SIGNALR_HUBS,
    })
    response = _request_json(
        f'{SIGNALR_BASE_URL}send?{params}',
        referer=f'{SOURCE_URL}/LatestMarket.aspx',
        data={
            'H': 'stockTickerHub',
            'M': 'GetAllStocks',
            'A': [],
            'I': '0',
        },
    )
    stocks = response.get('R', {}).get('Stocks') if isinstance(response, dict) else None
    if not isinstance(stocks, dict) or not stocks:
        raise MerolaganiFeedError('Merolagani returned no live stock records.')
    return stocks


def _extract_top_movers(stocks):
    if not isinstance(stocks, dict):
        raise MerolaganiFeedError('Merolagani returned an invalid live stock response.')

    gainers = []
    losers = []
    market_date = None
    for record in stocks.values():
        if not isinstance(record, dict):
            continue
        symbol = str(record.get('s') or '').strip()
        name = str(record.get('n') or '').strip()
        if not symbol or not name:
            continue
        try:
            price = _number(record.get('lp'), 'last-traded price')
            change = _number(record.get('c'), 'point change')
            percentage_change = _number(record.get('pc'), 'percentage change')
            record_date = _market_datetime(record.get('d'))
        except MerolaganiFeedError:
            continue
        if market_date is None or record_date > market_date:
            market_date = record_date
        if percentage_change > 0:
            target = gainers
        elif percentage_change < 0:
            target = losers
        else:
            continue
        target.append({
            'symbol': symbol,
            'name': name,
            'price': price,
            'change': change,
            'percentage_change': percentage_change,
        })

    if not gainers or not losers or market_date is None:
        raise MerolaganiFeedError('Merolagani did not provide valid top-gainer and top-loser data.')
    gainers.sort(key=lambda mover: mover['percentage_change'], reverse=True)
    losers.sort(key=lambda mover: mover['percentage_change'])
    return {
        'gainers': gainers[:10],
        'losers': losers[:10],
        'market_date': market_date,
    }


def get_top_movers():
    """Fetch and briefly cache the top gainers and losers from Merolagani."""
    def fetch():
        movers = _extract_top_movers(_request_stock_snapshot())
        return {
            **movers,
            'source': SOURCE_NAME,
            'source_url': f'{SOURCE_URL}/LatestMarket.aspx',
            'fetched_at': timezone.now(),
        }

    return cache.get_or_set('merolagani-top-movers', fetch, timeout=TOP_MOVERS_CACHE_SECONDS)


def _extract_latest_news(payload):
    if not isinstance(payload, list):
        raise MerolaganiFeedError('Merolagani returned an invalid latest-news response.')

    latest_news = []
    for record in payload:
        if not isinstance(record, dict):
            continue
        title = _plain_text(record.get('newsTitle'))
        summary = _plain_text(record.get('newsOverview'))
        try:
            published_at = datetime.fromisoformat(record.get('newsDateAD', ''))
        except (TypeError, ValueError) as exc:
            raise MerolaganiFeedError(
                'Merolagani returned an invalid latest-news publication date.'
            ) from exc
        if not title:
            continue
        if timezone.is_naive(published_at):
            published_at = timezone.make_aware(published_at, timezone.get_current_timezone())
        image_path = str(record.get('imagePath') or '').replace('\\', '/').lstrip('/')
        image_url = f'{IMAGE_BASE_URL}{image_path}' if image_path else ''
        news_id = record.get('newsID')
        latest_news.append({
            'title': title,
            'summary': summary,
            'published_at': published_at,
            'image_url': image_url,
            'source_url': f'{SOURCE_URL}/NewsDetail.aspx?newsID={news_id}',
        })
    return latest_news


def _request_latest_news(query=''):
    params = {
        'type': 'get_news',
        'newsID': '0',
        'newsCategoryID': '0',
        'symbol': '',
        'page': '1',
        'pageSize': str(LATEST_NEWS_LIMIT),
        'popular': 'false',
        'includeFeatured': 'true',
        'news': query,
        'languageType': 'NP',
    }
    payload = _request_json(
        f'{NEWS_API_URL}?{urlencode(params)}',
        referer=f'{SOURCE_URL}/NewsList.aspx?popular=false',
    )
    return _extract_latest_news(payload)


def get_latest_news(query=''):
    """Fetch Merolagani's current news list and cache unfiltered results briefly."""
    if query:
        return _request_latest_news(query)

    return cache.get_or_set(
        'merolagani-latest-news',
        _request_latest_news,
        timeout=LATEST_NEWS_CACHE_SECONDS,
    )
