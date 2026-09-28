import re
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command, CommandError
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Analysis, Category, Company, Dividend, IPO, MarketHistory, MarketSummary, News
from .services.nepse_chart import sync_nepse_chart_history
from .services.nepse import (
    NepseFeedError,
    SOURCE_NAME,
    _extract_market_data,
    refresh_market_data,
)
from .services.merolagani import (
    SOURCE_NAME as MEROLAGANI_SOURCE_NAME,
    MerolaganiFeedError,
    _extract_top_movers,
    _extract_latest_news,
    _request_latest_news,
    _request_stock_snapshot,
    get_latest_news,
    get_top_movers,
)


class NepseFeedTests(TestCase):
    def test_extracts_official_nepse_and_market_summary_fields(self):
        summary_payload = {
            'data': {
                'totalTurnover': '1,234,500.50',
                'totalTransactions': 321,
                'totalTradedShares': 7890,
                'totalMarketCap': 4567890000,
            }
        }
        index_payload = {
            'data': [
                {
                    'index': 'NEPSE',
                    'currentValue': 2800.5,
                    'change': -12.25,
                    'percentageChange': -0.44,
                },
                {
                    'index': 'Sensitive',
                    'currentValue': 1900.75,
                    'change': 4.5,
                    'percentageChange': 0.24,
                },
            ]
        }

        result = _extract_market_data(summary_payload, index_payload)

        self.assertEqual(result['nepse_index'], 2800.5)
        self.assertEqual(result['nepse_change'], -12.25)
        self.assertEqual(result['sensitive_index'], 1900.75)
        self.assertEqual(result['turnover'], 1234500.50)
        self.assertEqual(result['transactions'], 321)
        self.assertEqual(result['volume'], 7890)
        self.assertEqual(result['source'], SOURCE_NAME)

    def test_extracts_top_movers_from_merolagani_stock_snapshot(self):
        market_date = '2026/09/28 15:00:00'
        stocks = {
            'GAIN': {'s': 'GAIN', 'n': 'Gainer Company', 'lp': 425.5, 'c': 15.5, 'pc': 3.78, 'd': market_date},
            'LOSS': {'s': 'LOSS', 'n': 'Loser Company', 'lp': 210, 'c': -8, 'pc': -3.67, 'd': market_date},
            'EVEN': {'s': 'EVEN', 'n': 'Unchanged Company', 'lp': 100, 'c': 0, 'pc': 0, 'd': market_date},
        }

        movers = _extract_top_movers(stocks)

        self.assertEqual(movers['gainers'][0]['symbol'], 'GAIN')
        self.assertEqual(movers['gainers'][0]['price'], Decimal('425.5'))
        self.assertEqual(movers['losers'][0]['symbol'], 'LOSS')
        self.assertEqual(movers['market_date'], timezone.make_aware(
            timezone.datetime(2026, 9, 28, 15, 0),
            timezone.get_current_timezone(),
        ))

    @patch('news.services.merolagani._request_stock_snapshot')
    def test_fetches_and_caches_top_gainers_and_losers_from_merolagani(self, request_snapshot):
        cache.delete('merolagani-top-movers')
        self.addCleanup(cache.delete, 'merolagani-top-movers')
        request_snapshot.return_value = {
            'GAIN': {'s': 'GAIN', 'n': 'Gainer', 'lp': 425.5, 'c': 15.5, 'pc': 3.78, 'd': '2026/09/28 15:00:00'},
            'LOSS': {'s': 'LOSS', 'n': 'Loser', 'lp': 210, 'c': -8, 'pc': -3.67, 'd': '2026/09/28 15:00:00'},
        }

        movers = get_top_movers()
        cached_movers = get_top_movers()

        self.assertEqual(movers['gainers'][0]['symbol'], 'GAIN')
        self.assertEqual(movers['losers'][0]['symbol'], 'LOSS')
        self.assertEqual(movers['source'], MEROLAGANI_SOURCE_NAME)
        self.assertEqual(movers['source_url'], 'https://merolagani.com/LatestMarket.aspx')
        self.assertIsNotNone(movers['market_date'])
        self.assertIsNotNone(movers['fetched_at'])
        self.assertEqual(cached_movers, movers)
        request_snapshot.assert_called_once()

    @patch('news.services.merolagani._request_json')
    def test_requests_live_stocks_through_merolagani_signalr_api(self, request_json):
        stocks = {'GAIN': {'s': 'GAIN'}}
        request_json.side_effect = [
            {'ConnectionToken': 'test-token'},
            {'R': {'Stocks': stocks}},
        ]

        result = _request_stock_snapshot()

        self.assertEqual(result, stocks)
        self.assertEqual(request_json.call_count, 2)
        self.assertIn('/signalr/negotiate?', request_json.call_args_list[0].args[0])
        self.assertIn('/signalr/send?', request_json.call_args_list[1].args[0])
        self.assertEqual(
            request_json.call_args_list[1].kwargs['data'],
            {'H': 'stockTickerHub', 'M': 'GetAllStocks', 'A': [], 'I': '0'},
        )

    def test_extracts_latest_news_from_merolagani_payload(self):
        news = _extract_latest_news([{
            'newsID': 123,
            'newsTitle': 'Market update',
            'newsOverview': '<p>Market &amp; company <b>update</b>.</p>',
            'newsDateAD': '2026-09-28T15:00:00',
            'imagePath': r'Uploads\Repository\photo.jpg',
        }])

        self.assertEqual(news[0]['title'], 'Market update')
        self.assertEqual(news[0]['summary'], 'Market & company update.')
        self.assertEqual(news[0]['image_url'], 'https://images.merolagani.com/Uploads/Repository/photo.jpg')
        self.assertEqual(news[0]['source_url'], 'https://merolagani.com/NewsDetail.aspx?newsID=123')
        self.assertEqual(
            timezone.localtime(news[0]['published_at']).strftime('%Y-%m-%d %H:%M'),
            '2026-09-28 15:00',
        )

    @patch('news.services.merolagani._request_latest_news')
    def test_fetches_and_caches_latest_news(self, request_news):
        cache.delete('merolagani-latest-news')
        self.addCleanup(cache.delete, 'merolagani-latest-news')
        request_news.return_value = [{'title': 'Latest story'}]

        first = get_latest_news()
        second = get_latest_news()

        self.assertEqual(first, second)
        request_news.assert_called_once_with()

    @patch('news.services.merolagani._request_json', return_value=[])
    def test_requests_latest_news_from_merolagani_news_api(self, request_json):
        _request_latest_news('bank')

        url = request_json.call_args.args[0]
        self.assertIn('type=get_news', url)
        self.assertIn('languageType=NP', url)
        self.assertIn('news=bank', url)

    @patch('news.services.nepse._request_json')
    def test_refresh_persists_a_summary_and_real_chart_point(self, request_json):
        request_json.side_effect = [
            {'data': {'totalTurnover': 1000, 'totalTransactions': 10}},
            {'data': [{'index': 'NEPSE', 'currentValue': 2801.25}]},
        ]

        summary = refresh_market_data()

        self.assertEqual(summary.source, SOURCE_NAME)
        self.assertEqual(MarketSummary.objects.count(), 1)
        history = MarketHistory.objects.get()
        self.assertEqual(history.nepse_value, summary.nepse_index)
        self.assertEqual(history.source, SOURCE_NAME)

    @patch('news.services.nepse_chart.get_nepse_chart_data', return_value=[
        {'time': 1790209800, 'close': 2654.28},
        {'time': 1790296200, 'close': 2618.03},
    ])
    def test_external_chart_history_is_imported_as_sourced_database_records(self, get_history):
        sync_nepse_chart_history('1w')

        records = list(MarketHistory.objects.filter(source='Merolagani').order_by('date'))
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].nepse_value, Decimal('2654.28'))
        self.assertIsNone(records[0].nepse_change)
        self.assertEqual(records[1].nepse_change, Decimal('-36.25'))
        self.assertEqual(records[1].nepse_percentage.quantize(Decimal('0.01')), Decimal('-1.37'))
        self.assertIsNone(records[1].turnover)
        self.assertIsNone(records[1].volume)
        get_history.assert_called_once_with('1w')

    def test_home_hides_unverified_seed_market_values(self):
        MarketSummary.objects.create(nepse_index=9999, source='Demo data')
        MarketHistory.objects.create(nepse_value=9999, source='Demo data')
        category = Category.objects.create(name='Demo', slug='demo')
        News.objects.create(
            title='Fake seeded headline',
            slug='fake-seeded-headline',
            category=category,
            summary='Synthetic market content',
            content='Synthetic market content',
            is_published=True,
        )

        with patch('news.views.get_latest_news', return_value=[]):
            response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'No recent verified NEPSE summary')
        self.assertNotContains(response, 'currently unavailable')
        self.assertNotContains(response, '9999')
        self.assertNotContains(response, 'Fake seeded headline')

    def test_unverified_news_cannot_be_opened_publicly(self):
        category = Category.objects.create(name='News', slug='verified-news')
        article = News.objects.create(
            title='Unverified article',
            slug='unverified-article',
            category=category,
            summary='Not checked',
            content='Not checked',
            is_published=True,
        )

        self.assertFalse(article.is_verified)
        with patch('news.views.get_latest_news', return_value=[]):
            self.assertEqual(self.client.get(reverse('news_list')).status_code, 200)
        self.assertEqual(
            self.client.get(reverse('news_detail', args=[article.slug])).status_code,
            404,
        )

    def test_verification_requires_a_source_url(self):
        category = Category.objects.create(name='News', slug='source-news')
        article = News(
            title='Sourced story',
            slug='sourced-story',
            category=category,
            summary='A sourced story',
            content='A sourced story',
            is_published=True,
            is_verified=True,
        )

        with self.assertRaises(ValidationError):
            article.full_clean()

    def test_unverified_company_quote_is_not_exposed(self):
        Company.objects.create(symbol='DEMO', name='Sample company', sector='Demo')

        with patch('news.views.get_top_movers', return_value={}):
            response = self.client.get(reverse('company_list'))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Sample company')
        self.assertEqual(
            self.client.get(reverse('company_detail', args=['DEMO'])).status_code,
            404,
        )

    @patch('news.views.get_top_movers')
    def test_company_directory_shows_merolagani_top_gainers_and_losers(self, get_movers):
        get_movers.return_value = {
            'gainers': [{
                'symbol': 'GAIN',
                'name': 'Gainer Company',
                'price': Decimal('425.50'),
                'change': Decimal('15.50'),
                'percentage_change': Decimal('3.78'),
            }],
            'losers': [{
                'symbol': 'LOSS',
                'name': 'Loser Company',
                'price': Decimal('210.00'),
                'change': Decimal('-8.00'),
                'percentage_change': Decimal('-3.67'),
            }],
            'source': MEROLAGANI_SOURCE_NAME,
            'source_url': 'https://merolagani.com/LatestMarket.aspx',
            'market_date': timezone.make_aware(
                timezone.datetime(2026, 9, 28, 15, 0),
                timezone.get_current_timezone(),
            ),
            'fetched_at': timezone.now(),
        }

        response = self.client.get(reverse('company_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="gainers"')
        self.assertContains(response, 'id="losers"')
        self.assertContains(response, 'Gainer Company')
        self.assertContains(response, '425.50')
        self.assertContains(response, '+3.78%')
        self.assertContains(response, 'Loser Company')
        self.assertContains(response, '210.00')
        self.assertContains(response, '-3.67%')
        self.assertContains(response, MEROLAGANI_SOURCE_NAME)
        self.assertContains(response, 'https://merolagani.com/LatestMarket.aspx')
        self.assertContains(response, 'Market data as of:', count=2)
        self.assertContains(response, 'Sep 28, 2026 15:00 NPT', count=2)

    @patch('news.views.get_top_movers')
    def test_company_directory_shows_clear_message_when_merolagani_unavailable(self, get_movers):
        get_movers.side_effect = MerolaganiFeedError('Feed unavailable.')

        response = self.client.get(reverse('company_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Live top gainers and losers are currently unavailable from Merolagani.')
        self.assertContains(response, 'Visit Merolagani')
        self.assertContains(response, 'id="gainers"')
        self.assertContains(response, 'id="losers"')

    @patch('news.views.get_latest_news')
    def test_homepage_shows_live_merolagani_latest_news(self, get_news):
        get_news.return_value = [{
            'title': 'Merolagani market headline',
            'summary': 'Latest market update.',
            'published_at': timezone.now(),
            'image_url': 'https://images.merolagani.com/news.jpg',
            'source_url': 'https://merolagani.com/NewsDetail.aspx?newsID=123',
        }]

        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Latest News from Merolagani')
        self.assertContains(response, 'Merolagani market headline')
        self.assertContains(response, 'https://merolagani.com/NewsDetail.aspx?newsID=123')

    @patch('news.views.get_latest_news')
    def test_news_page_shows_live_feed_and_verified_market_desk_news(self, get_news):
        get_news.return_value = [{
            'title': 'Merolagani market headline',
            'summary': 'Latest market update.',
            'published_at': timezone.now(),
            'image_url': '',
            'source_url': 'https://merolagani.com/NewsDetail.aspx?newsID=123',
        }]
        category = Category.objects.create(name='News', slug='verified-merolagani-test')
        News.objects.create(
            title='Verified Market Desk headline',
            slug='verified-market-desk-headline',
            category=category,
            summary='Verified local story.',
            content='Verified local story.',
            is_published=True,
            is_verified=True,
            source_url='https://example.com/story',
        )

        response = self.client.get(reverse('news_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Latest News from Merolagani')
        self.assertContains(response, 'Merolagani market headline')
        self.assertContains(response, 'Verified Market Desk headline')
        get_news.assert_called_once_with('')

    def test_demo_loader_does_not_erase_existing_records(self):
        category = Category.objects.create(name='Kept', slug='kept')
        News.objects.create(
            title='Keep this story',
            slug='keep-this-story',
            category=category,
            summary='Keep',
            content='Keep',
        )

        with self.assertRaises(CommandError):
            call_command('load_demo_data')

        self.assertTrue(News.objects.filter(slug='keep-this-story').exists())

    def test_homepage_renders_standalone_nepse_chart(self):
        with patch('news.views.get_latest_news', return_value=[]):
            response = self.client.get(reverse('home'))

        self.assertContains(response, 'id="nepseIndexChart"')
        self.assertContains(response, 'Historical index data:')
        self.assertContains(response, 'https://www.merolagani.com/indices.aspx')
        self.assertContains(response, 'data-chart-period="1d"')
        self.assertContains(response, 'data-chart-period="1w"')
        self.assertContains(response, '/api/market/nepse/')
        self.assertContains(response, 'id="nepseLatestValue"')
        self.assertContains(response, 'id="nepseLatestChange"')
        self.assertContains(response, 'id="nepseLatestPercentage"')
        self.assertContains(response, 'id="nepseLatestTurnover"')
        self.assertContains(response, 'id="nepseLatestTurnoverSource"')
        self.assertContains(response, 'Market turnover (NPR)')
        self.assertNotContains(response, 'https://www.sharesansar.com/nepse-candlestick-chart')
        self.assertNotContains(response, '<iframe')

    @patch('news.views.sync_nepse_chart_history')
    def test_database_chart_api_returns_market_history_records_and_tooltip_data(self, sync_history):
        history = MarketHistory.objects.create(
            date=timezone.now() - timedelta(days=5),
            nepse_value=Decimal('2654.28'),
            nepse_change=Decimal('12.25'),
            nepse_percentage=Decimal('0.46'),
            turnover=Decimal('123456.78'),
            volume=7890,
            transactions=321,
            source='Manual',
        )

        response = self.client.get(reverse('market_nepse_api'), {'period': '1w'})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload['provider'], 'Merolagani')
        self.assertEqual(payload['provider_url'], 'https://www.merolagani.com/indices.aspx')
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertEqual(payload['labels'], [timezone.localtime(history.date).isoformat()])
        self.assertEqual(payload['values'], [2654.28])
        self.assertEqual(payload['changes'], [12.25])
        self.assertEqual(payload['percentages'], [0.46])
        self.assertEqual(payload['turnovers'], [123456.78])
        self.assertEqual(payload['volumes'], [7890])
        self.assertEqual(payload['transactions'], [321])
        self.assertEqual(payload['sources'], ['Manual'])
        sync_history.assert_called_once_with('1w')

    @patch('news.views.sync_nepse_chart_history')
    def test_database_chart_api_includes_recent_verified_market_turnover(self, sync_history):
        summary = MarketSummary.objects.create(
            date=timezone.now(),
            turnover=Decimal('1234567890.50'),
            source='Nepal Stock Exchange API',
        )

        response = self.client.get(reverse('market_nepse_api'), {'period': '1w'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['market_summary'], {
            'turnover': 1234567890.5,
            'date': timezone.localtime(summary.date).isoformat(),
            'source': 'Nepal Stock Exchange API',
        })
        sync_history.assert_called_once_with('1w')

    @patch('news.views.sync_nepse_chart_history')
    def test_database_chart_api_does_not_use_stale_or_demo_turnover(self, sync_history):
        MarketSummary.objects.create(
            date=timezone.now() - timedelta(days=2),
            turnover=Decimal('1234567890.50'),
            source='Nepal Stock Exchange API',
        )
        MarketSummary.objects.create(
            date=timezone.now(),
            turnover=Decimal('9876543210.50'),
            source='Demo data',
        )

        response = self.client.get(reverse('market_nepse_api'), {'period': '1w'})

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()['market_summary'])
        sync_history.assert_called_once_with('1w')

    def test_database_chart_api_excludes_legacy_demo_history(self):
        MarketHistory.objects.create(
            date=timezone.now(),
            nepse_value=9999,
            source='Demo data',
        )

        with patch('news.views.sync_nepse_chart_history'):
            response = self.client.get(reverse('market_nepse_api'), {'period': '1d'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['values'], [])

    def test_chart_api_rejects_unsupported_periods(self):
        response = self.client.get(reverse('market_nepse_api'), {'period': 'all'})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {'error': 'Choose a valid chart period.'})


class AuthenticationFlowTests(TestCase):
    def test_homepage_has_login_and_registration_actions(self):
        with patch('news.views.get_latest_news', return_value=[]):
            response = self.client.get(reverse('home'))

        self.assertContains(response, 'Create a free account')
        self.assertContains(response, 'Already a member?')
        self.assertContains(response, 'href="/register/"')
        self.assertContains(response, 'href="/login/"')

    def test_homepage_uses_news_portal_layout_stylesheet(self):
        with patch('news.views.get_latest_news', return_value=[]):
            response = self.client.get(reverse('home'))

        self.assertContains(response, 'css/home-news.css')
        self.assertContains(response, 'Markets move.')
        self.assertContains(response, 'THE MARKET DESK')

    def test_public_login_url_resolves_to_the_portal_login_form(self):
        self.assertEqual(reverse('login'), '/login/')
        response = self.client.get(reverse('login'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Username or email')

    def test_legacy_accounts_login_url_redirects_to_portal_login(self):
        response = self.client.get('/accounts/login/?next=/bookmarks/')

        self.assertRedirects(response, '/login/?next=/bookmarks/')

    def test_registration_creates_user_and_signs_them_in(self):
        response = self.client.post(reverse('register'), {
            'username': 'market_reader',
            'email': 'Reader@Example.com',
            'password1': 'Strong-Reader-Password-2026!',
            'password2': 'Strong-Reader-Password-2026!',
        })

        self.assertRedirects(response, reverse('profile'))
        user = User.objects.get(username='market_reader')
        self.assertEqual(user.email, 'reader@example.com')
        self.assertIn('_auth_user_id', self.client.session)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(
            username='existing', email='reader@example.com', password='Strong-Reader-Password-2026!'
        )

        response = self.client.post(reverse('register'), {
            'username': 'another_reader',
            'email': 'READER@example.com',
            'password1': 'Strong-Reader-Password-2026!',
            'password2': 'Strong-Reader-Password-2026!',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')
        self.assertEqual(User.objects.count(), 1)

    def test_login_respects_safe_next_and_remember_me(self):
        User.objects.create_user(
            username='market_reader', email='reader@example.com',
            password='Strong-Reader-Password-2026!'
        )

        response = self.client.post(reverse('login'), {
            'username': 'market_reader',
            'password': 'Strong-Reader-Password-2026!',
            'remember_me': 'on',
            'next': 'https://attacker.example/',
        })

        self.assertRedirects(response, reverse('profile'))
        self.assertEqual(
            self.client.session.get_expiry_age(),
            1209600,
        )

    def test_member_can_sign_in_using_email(self):
        User.objects.create_user(
            username='market_reader', email='Reader@Example.com',
            password='Strong-Reader-Password-2026!'
        )

        response = self.client.post(reverse('login'), {
            'username': 'reader@example.com',
            'password': 'Strong-Reader-Password-2026!',
        })

        self.assertRedirects(response, reverse('profile'))
        self.assertIn('_auth_user_id', self.client.session)

    def test_invalid_login_shows_a_clear_error_and_does_not_authenticate(self):
        User.objects.create_user(
            username='market_reader', email='reader@example.com',
            password='Strong-Reader-Password-2026!'
        )

        response = self.client.post(reverse('login'), {
            'username': 'reader@example.com',
            'password': 'not-the-password',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please enter a correct username and password')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_member_can_log_out_using_post(self):
        user = User.objects.create_user(
            username='market_reader', email='reader@example.com',
            password='Strong-Reader-Password-2026!'
        )
        self.client.force_login(user)

        response = self.client.post(reverse('logout'))

        self.assertRedirects(response, reverse('home'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_password_reset_form_is_available(self):
        response = self.client.get(reverse('password_reset'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Reset your password')

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_password_reset_email_link_completes_the_password_change(self):
        User.objects.create_user(
            username='market_reader',
            email='reader@example.com',
            password='Strong-Reader-Password-2026!',
        )

        response = self.client.post(reverse('password_reset'), {'email': 'reader@example.com'})

        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        reset_path = re.search(r'http://testserver(/[^\s]+)', mail.outbox[0].body).group(1)
        reset_response = self.client.get(reset_path)
        self.assertEqual(reset_response.status_code, 302)
        reset_path = reset_response.url
        reset_response = self.client.get(reset_path)
        self.assertEqual(reset_response.status_code, 200)
        self.assertContains(reset_response, 'Choose a new password')

        response = self.client.post(reset_path, {
            'new_password1': 'Updated-Reader-Password-2026!',
            'new_password2': 'Updated-Reader-Password-2026!',
        })

        self.assertRedirects(response, reverse('password_reset_complete'))
        response = self.client.post(reverse('login'), {
            'username': 'reader@example.com',
            'password': 'Updated-Reader-Password-2026!',
        })
        self.assertRedirects(response, reverse('profile'))

    def test_admin_dashboard_shows_market_operations(self):
        staff = User.objects.create_superuser(
            username='admin', email='admin@example.com', password='Strong-Admin-Password-2026!'
        )
        MarketHistory.objects.create(
            nepse_value=Decimal('2629.81'),
            source='Merolagani',
        )
        self.client.force_login(staff)

        response = self.client.get(reverse('admin:index'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="admin-standalone"')
        self.assertContains(response, 'aria-label="Admin navigation"')
        self.assertNotContains(response, 'id="content-main"')
        self.assertNotContains(response, 'id="app-list"')
        self.assertNotContains(response, 'Recent actions')
        self.assertNotContains(response, 'Site administration')
        self.assertContains(response, 'MARKET DESK / OVERVIEW')
        self.assertContains(response, 'OFFICIAL MARKET FEED')
        self.assertContains(response, 'Items needing attention')
        self.assertContains(response, 'awaiting verification')
        self.assertContains(response, 'comments to review')
        self.assertContains(response, 'unread message')
        self.assertContains(response, 'admin-date-chip')
        self.assertContains(response, 'Recent news')
        self.assertContains(response, 'Quick actions')
        self.assertContains(response, 'refresh_nepse_data')
        self.assertContains(response, 'Refresh now')
        self.assertContains(response, 'NEPSE chart API history')
        self.assertContains(response, 'Merolagani')
        self.assertContains(response, '2629.81')
        self.assertContains(response, 'Manage stored points')
        for route_name in (
            'admin:news_news_changelist',
            'admin:news_news_add',
            'admin:news_marketsummary_changelist',
            'admin:news_analysis_add',
            'admin:news_company_add',
            'admin:news_ipo_add',
            'admin:news_dividend_add',
            'admin:news_educationalarticle_add',
            'admin:news_video_add',
            'admin:news_marketevent_add',
            'admin:news_category_changelist',
            'admin:auth_user_changelist',
            'admin:news_educationalarticle_changelist',
            'admin:news_video_changelist',
        ):
            self.assertEqual(self.client.get(reverse(route_name)).status_code, 200)
        self.assertContains(response, 'Add a market video')
        self.assertContains(response, 'News awaiting verification')

    def test_admin_login_uses_custom_market_desk_page(self):
        response = self.client.get(reverse('admin:login') + '?next=/admin/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="admin-login-page"')
        self.assertContains(response, 'Welcome back')
        self.assertContains(response, 'Sign in to workspace')
        self.assertContains(response, 'name="next" value="/admin/"')
        self.assertNotContains(response, 'id="site-name"')
        self.assertNotContains(response, 'class="login"')

    def test_admin_record_pages_use_market_desk_shell_instead_of_django_sidebar(self):
        staff = User.objects.create_superuser(
            username='admin', email='admin@example.com', password='Strong-Admin-Password-2026!'
        )
        self.client.force_login(staff)

        response = self.client.get(reverse('admin:news_analysis_changelist'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="admin-topbar"')
        self.assertContains(response, 'aria-label="Market Desk navigation"')
        self.assertContains(response, 'NEPSE chart history')
        self.assertContains(response, 'id="changelist"')
        self.assertNotContains(response, 'id="nav-sidebar"')
        self.assertNotContains(response, 'AUTHENTICATION AND AUTHORIZATION')
        self.assertNotContains(response, 'NEWS')

    def test_market_history_admin_changelist_loads_real_history_without_date_truncation(self):
        staff = User.objects.create_superuser(
            username='market_admin',
            email='market_admin@example.com',
            password='Strong-Admin-Password-2026!',
        )
        MarketHistory.objects.create(
            date=timezone.now(),
            nepse_value=Decimal('2629.81'),
            source='Merolagani',
        )
        self.client.force_login(staff)

        response = self.client.get(reverse('admin:news_markethistory_changelist'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '2629.81')
        self.assertContains(response, 'Merolagani')
        self.assertNotContains(response, 'date hierarchy')

    def test_public_navigation_pages_load_dynamic_content_lists(self):
        for route_name in (
            'home',
            'news_list',
            'analysis_list',
            'company_list',
            'ipo_list',
            'dividend_list',
            'technical_analysis',
            'fundamental_analysis',
            'education_list',
            'video_list',
        ):
            with self.subTest(route=route_name):
                with patch('news.views.get_top_movers', return_value={}), \
                        patch('news.views.get_latest_news', return_value=[]):
                    response = self.client.get(reverse(route_name))
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, 'No source-verified')

    def test_admin_refresh_market_action_reports_missing_feed_token(self):
        staff = User.objects.create_superuser(
            username='admin', email='admin@example.com', password='Strong-Admin-Password-2026!'
        )
        self.client.force_login(staff)

        response = self.client.post(reverse('admin:refresh-market'), follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Set NEPSE_API_TOKEN')


class AdminContentPublishingTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='content_admin',
            email='content-admin@example.com',
            password='Strong-Admin-Password-2026!',
        )
        self.client.force_login(self.admin)

    def test_news_added_with_a_source_and_verification_is_visible_publicly(self):
        response = self.client.post(reverse('admin:news_news_add'), {
            'title': 'Verified market update',
            'slug': 'verified-market-update',
            'category': '',
            'image': '',
            'summary': 'A sourced market update.',
            'content': 'Details from the original market notice.',
            'author': 'Market Desk',
            'published_date_0': '2026-09-27',
            'published_date_1': '12:00:00',
            'is_featured': '',
            'is_published': 'on',
            'is_verified': 'on',
            'source_url': 'https://example.com/market-update',
            'views': '0',
            'tags': '',
            'featured_image': '',
            'is_breaking': '',
            '_save': 'Save',
        })

        self.assertEqual(response.status_code, 302)
        article = News.objects.get(slug='verified-market-update')
        self.assertTrue(article.is_published)
        self.assertTrue(article.is_verified)
        with patch('news.views.get_latest_news', return_value=[]):
            self.assertContains(self.client.get(reverse('news_list')), article.title)
            self.assertContains(self.client.get(reverse('home')), article.title)

    def test_admin_cannot_verify_news_without_adding_a_source_url(self):
        response = self.client.post(reverse('admin:news_news_add'), {
            'title': 'Unsourced update',
            'slug': 'unsourced-update',
            'category': '',
            'image': '',
            'summary': 'A market update.',
            'content': 'Details without a source.',
            'author': 'Market Desk',
            'published_date_0': '2026-09-27',
            'published_date_1': '12:00:00',
            'is_published': 'on',
            'is_verified': 'on',
            'source_url': '',
            'views': '0',
            'tags': '',
            'featured_image': '',
            '_save': 'Save',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'A source URL is required')
        self.assertFalse(News.objects.filter(slug='unsourced-update').exists())

    def test_unverified_admin_news_is_listed_as_awaiting_verification(self):
        News.objects.create(
            title='Pending sourced update',
            slug='pending-sourced-update',
            summary='Awaiting review.',
            content='Awaiting verification.',
        )

        response = self.client.get(reverse('admin:index'))

        self.assertContains(response, 'Pending sourced update')
        self.assertContains(response, 'Needs verification')

    def test_analysis_type_routes_show_only_their_admin_selected_content(self):
        Analysis.objects.create(
            title='Technical outlook',
            slug='technical-outlook',
            analysis_type='technical',
            summary='A technical outlook.',
            content='Technical analysis.',
            source_url='https://example.com/technical',
            is_verified=True,
        )
        Analysis.objects.create(
            title='Fundamental outlook',
            slug='fundamental-outlook',
            analysis_type='fundamental',
            summary='A fundamental outlook.',
            content='Fundamental analysis.',
            source_url='https://example.com/fundamental',
            is_verified=True,
        )

        technical = self.client.get(reverse('technical_analysis'))
        fundamental = self.client.get(reverse('fundamental_analysis'))

        self.assertContains(technical, 'Technical outlook')
        self.assertNotContains(technical, 'Fundamental outlook')
        self.assertContains(fundamental, 'Fundamental outlook')
        self.assertNotContains(fundamental, 'Technical outlook')

    def test_verified_ipo_and_dividend_records_appear_from_admin_managed_data(self):
        company = Company.objects.create(
            name='Verified Power',
            symbol='VPOWER',
            sector='Hydropower',
        )
        IPO.objects.create(
            company='Verified Power',
            issue_name='Verified Power IPO',
            slug='verified-power-ipo',
            opening_date='2026-10-01',
            closing_date='2026-10-15',
            source_url='https://example.com/ipo-notice',
            is_verified=True,
        )
        Dividend.objects.create(
            company=company,
            fiscal_year='2082/83',
            cash_dividend=10,
            announcement_date='2026-09-27',
            source_url='https://example.com/dividend-notice',
            is_verified=True,
        )

        self.assertContains(self.client.get(reverse('ipo_list')), 'Verified Power IPO')
        self.assertContains(self.client.get(reverse('dividend_list')), 'Verified Power')
        self.assertContains(
            self.client.get(reverse('search'), {'q': 'VPOWER'}),
            'Verified Power',
        )
