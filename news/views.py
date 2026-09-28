import logging
from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.core.cache import cache
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from .forms import CommentForm, ContactForm, NewsletterSignupForm, PortalAuthenticationForm, RegistrationForm
from .models import Analysis, Bookmark, Comment, Company, ContactMessage, Dividend, EducationalArticle, IPO, MarketEvent, MarketHistory, MarketSummary, News, NewsletterSubscriber, Video
from .services.nepse_chart import (
    SOURCE_NAME as CHART_SOURCE_NAME,
    SOURCE_URL as CHART_SOURCE_URL,
    NepseChartError,
    sync_nepse_chart_history,
)
from .services.nepse import NepseFeedError, refresh_market_data
from .services.merolagani import MerolaganiFeedError, get_latest_news, get_top_movers

logger = logging.getLogger(__name__)


def nepse_chart_data(request):
    periods = {
        '1d': timedelta(days=1),
        '1w': timedelta(days=7),
        '1m': timedelta(days=30),
        '3m': timedelta(days=90),
        '6m': timedelta(days=180),
        '1y': timedelta(days=365),
    }
    period = request.GET.get('period', '6m').lower()
    if period not in periods:
        return JsonResponse({'error': 'Choose a valid chart period.'}, status=400)

    try:
        sync_nepse_chart_history(period)
    except NepseChartError:
        logger.exception('Unable to refresh historical NEPSE chart data.')

    cutoff = timezone.now() - periods[period]
    history = MarketHistory.objects.filter(
        date__gte=cutoff,
    ).exclude(source__iexact='Demo data').order_by('date')
    records = list(history.values(
        'date',
        'nepse_value',
        'nepse_change',
        'nepse_percentage',
        'turnover',
        'volume',
        'transactions',
        'source',
    ))
    market_summary = MarketSummary.objects.filter(
        source='Nepal Stock Exchange API',
        date__gte=timezone.now() - timedelta(hours=24),
    ).order_by('-date').first()
    market_turnover = (
        float(market_summary.turnover)
        if market_summary and market_summary.turnover > 0
        else None
    )
    response = JsonResponse({
        'provider': CHART_SOURCE_NAME,
        'provider_url': CHART_SOURCE_URL,
        'market_summary': {
            'turnover': market_turnover,
            'date': timezone.localtime(market_summary.date).isoformat(),
            'source': market_summary.source,
        } if market_summary else None,
        'labels': [
            timezone.localtime(record['date']).isoformat()
            for record in records
        ],
        'values': [float(record['nepse_value']) for record in records],
        'changes': [
            float(record['nepse_change']) if record['nepse_change'] is not None else None
            for record in records
        ],
        'percentages': [
            float(record['nepse_percentage']) if record['nepse_percentage'] is not None else None
            for record in records
        ],
        'turnovers': [
            float(record['turnover']) if record['turnover'] is not None else None
            for record in records
        ],
        'volumes': [record['volume'] for record in records],
        'transactions': [record['transactions'] for record in records],
        'sources': [record['source'] for record in records],
    })
    response['Cache-Control'] = 'no-store'
    return response


def home(request):
    if (
        settings.NEPSE_API_TOKEN
        and not cache.get('nepse-feed-refresh-cooldown')
        and cache.add('nepse-feed-refresh-lock', True, timeout=30)
    ):
        try:
            refresh_market_data()
            cache.set('nepse-feed-refresh-cooldown', True, timeout=300)
        except NepseFeedError:
            logger.exception('Unable to refresh market data from the official NEPSE feed.')
            cache.set('nepse-feed-refresh-cooldown', True, timeout=300)
        finally:
            cache.delete('nepse-feed-refresh-lock')

    verified_source = 'Nepal Stock Exchange API'
    now = timezone.now()
    summary = MarketSummary.objects.filter(
        source=verified_source, date__gte=now - timedelta(hours=24)
    ).order_by('-date').first()
    news = News.objects.filter(is_published=True, is_verified=True).order_by('-published_date')
    featured_news = list(news.filter(is_featured=True)[:3])
    if not featured_news:
        featured_news = list(news[:3])
    breaking = list(news.filter(is_breaking=True)[:3])
    latest_news = list(news.exclude(pk__in=[item.pk for item in featured_news])[:6])
    try:
        latest_market_news = get_latest_news()
        market_news_error = None
    except MerolaganiFeedError as exc:
        logger.warning('Unable to load latest news from Merolagani: %s', exc)
        latest_market_news = []
        market_news_error = 'Latest news from Merolagani is currently unavailable.'
    analysis = list(Analysis.objects.filter(is_published=True, is_verified=True).order_by('-published_date')[:4])
    companies = list(Company.objects.filter(
        is_verified=True,
        data_as_of__gte=now - timedelta(hours=24),
    ).order_by('-market_cap')[:6])
    open_ipos = list(IPO.objects.filter(is_verified=True).order_by('-opening_date')[:4])
    dividends = list(Dividend.objects.filter(is_verified=True).select_related('company').order_by('-announcement_date')[:4])
    trending = list(news.order_by('-views')[:5])
    education = list(EducationalArticle.objects.filter(is_published=True, is_verified=True).order_by('-published_date')[:4])
    videos = list(Video.objects.filter(is_published=True, is_verified=True).order_by('-published_date')[:4])
    events = list(MarketEvent.objects.filter(
        is_verified=True,
        date__gte=timezone.localdate(),
    ).order_by('date')[:5])
    return render(request, 'home.html', {
        'summary': summary,
        'featured_news': featured_news,
        'breaking': breaking,
        'latest_news': latest_news,
        'latest_market_news': latest_market_news,
        'market_news_error': market_news_error,
        'analysis': analysis,
        'companies': companies,
        'open_ipos': open_ipos,
        'dividends': dividends,
        'trending': trending,
        'education': education,
        'videos': videos,
        'events': events,
        'newsletter_form': NewsletterSignupForm(),
        'market_data_available': summary is not None,
        'market_feed_configured': bool(settings.NEPSE_API_TOKEN),
        'market_last_updated': summary.date if summary else None,
        'market_source': summary.source if summary else None,
    })


def news_list(request):
    queryset = News.objects.filter(is_published=True, is_verified=True).order_by('-published_date')
    query = request.GET.get('q', '')
    if query:
        queryset = queryset.filter(Q(title__icontains=query) | Q(summary__icontains=query) | Q(content__icontains=query))
    try:
        latest_market_news = get_latest_news(query)
        market_news_error = None
    except MerolaganiFeedError as exc:
        logger.warning('Unable to load latest news from Merolagani: %s', exc)
        latest_market_news = []
        market_news_error = 'Latest news from Merolagani is currently unavailable.'
    return render(request, 'news_list.html', {
        'news': queryset,
        'query': query,
        'latest_market_news': latest_market_news,
        'market_news_error': market_news_error,
    })


def news_detail(request, slug):
    article = get_object_or_404(News, slug=slug, is_published=True, is_verified=True)
    article.views += 1
    article.save(update_fields=['views'])
    related = News.objects.filter(is_published=True, is_verified=True).exclude(id=article.id).order_by('-published_date')[:5]
    comments = Comment.objects.filter(content_type=ContentType.objects.get_for_model(article), object_id=article.id, approved=True).order_by('-created_at')
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('login')
        form = CommentForm(request.POST)
        if form.is_valid():
            Comment.objects.create(user=request.user, content_type=ContentType.objects.get_for_model(article), object_id=article.id, comment=form.cleaned_data['comment'])
            return redirect('news_detail', slug=article.slug)
    else:
        form = CommentForm()
    return render(request, 'news_detail.html', {'article': article, 'related_articles': related, 'comments': comments, 'comment_form': form})


def analysis_list(request):
    items = Analysis.objects.filter(is_published=True, is_verified=True).order_by('-published_date')
    return render(request, 'analysis_list.html', {'items': items, 'page_title': 'Market Analysis'})


def analysis_detail(request, slug):
    item = get_object_or_404(Analysis, slug=slug, is_published=True, is_verified=True)
    item.views += 1
    item.save(update_fields=['views'])
    return render(request, 'analysis_detail.html', {'item': item})


def technical_analysis(request):
    items = Analysis.objects.filter(
        is_published=True,
        is_verified=True,
        analysis_type='technical',
    ).order_by('-published_date')
    return render(request, 'analysis_list.html', {'items': items, 'page_title': 'Technical Analysis'})


def fundamental_analysis(request):
    items = Analysis.objects.filter(
        is_published=True,
        is_verified=True,
        analysis_type='fundamental',
    ).order_by('-published_date')
    return render(request, 'analysis_list.html', {'items': items, 'page_title': 'Fundamental Analysis'})


def company_list(request):
    q = request.GET.get('q', '')
    queryset = Company.objects.filter(
        is_verified=True,
        data_as_of__gte=timezone.now() - timedelta(hours=24),
    )
    if q:
        queryset = queryset.filter(Q(name__icontains=q) | Q(symbol__icontains=q) | Q(sector__icontains=q))
    movers = None
    movers_error = None
    try:
        movers = get_top_movers()
    except MerolaganiFeedError as exc:
        logger.warning('Unable to load top gainers and losers: %s', exc)
        movers_error = 'Live top gainers and losers are currently unavailable from Merolagani.'
    return render(request, 'company_list.html', {
        'companies': queryset.order_by('-market_cap'),
        'query': q,
        'market_movers': movers,
        'market_movers_error': movers_error,
    })


def company_detail(request, symbol):
    company = get_object_or_404(
        Company,
        symbol=symbol,
        is_verified=True,
        data_as_of__gte=timezone.now() - timedelta(hours=24),
    )
    company_news = News.objects.filter(is_published=True, is_verified=True, title__icontains=company.name).order_by('-published_date')[:3]
    return render(request, 'company_detail.html', {'company': company, 'company_news': company_news})


def ipo_list(request):
    items = IPO.objects.filter(is_verified=True).order_by('opening_date')
    return render(request, 'ipo_list.html', {'items': items})


def ipo_detail(request, slug):
    item = get_object_or_404(IPO, slug=slug, is_verified=True)
    return render(request, 'ipo_detail.html', {'item': item})


def dividend_list(request):
    items = Dividend.objects.filter(
        is_verified=True,
    ).select_related('company').order_by('-announcement_date')
    return render(request, 'dividend_list.html', {
        'items': items,
        'years': items.values_list('fiscal_year', flat=True).distinct(),
    })


def market_calendar(request):
    events = MarketEvent.objects.filter(is_verified=True).order_by('date')
    return render(request, 'calendar.html', {'events': events})


def education_list(request):
    items = EducationalArticle.objects.filter(is_published=True, is_verified=True).order_by('-published_date')
    return render(request, 'education_list.html', {'items': items})


def education_detail(request, slug):
    item = get_object_or_404(EducationalArticle, slug=slug, is_published=True, is_verified=True)
    item.views += 1
    item.save(update_fields=['views'])
    return render(request, 'education_detail.html', {'item': item})


def video_list(request):
    items = Video.objects.filter(is_published=True, is_verified=True).order_by('-published_date')
    return render(request, 'video_list.html', {'items': items})


def video_detail(request, slug):
    item = get_object_or_404(Video, slug=slug, is_published=True, is_verified=True)
    item.views += 1
    item.save(update_fields=['views'])
    return render(request, 'video_detail.html', {'item': item})


def search(request):
    query = request.GET.get('q', '').strip()
    results = []
    if query:
        results = [
            ('News', News.objects.filter(is_published=True, is_verified=True).filter(Q(title__icontains=query) | Q(summary__icontains=query)).order_by('-published_date')[:10]),
            ('Companies', Company.objects.filter(
                is_verified=True,
                data_as_of__gte=timezone.now() - timedelta(hours=24),
            ).filter(Q(name__icontains=query) | Q(symbol__icontains=query) | Q(sector__icontains=query))[:10]),
            ('Analysis', Analysis.objects.filter(is_published=True, is_verified=True).filter(Q(title__icontains=query) | Q(summary__icontains=query)).order_by('-published_date')[:10]),
            ('IPO', IPO.objects.filter(is_verified=True).filter(Q(issue_name__icontains=query) | Q(company__icontains=query))[:10]),
            ('Dividend', Dividend.objects.filter(
                is_verified=True,
            ).filter(
                Q(company__name__icontains=query)
                | Q(company__symbol__icontains=query)
                | Q(fiscal_year__icontains=query)
            )[:10]),
            ('Education', EducationalArticle.objects.filter(is_published=True, is_verified=True).filter(Q(title__icontains=query) | Q(summary__icontains=query)).order_by('-published_date')[:10]),
            ('Videos', Video.objects.filter(is_published=True, is_verified=True).filter(Q(title__icontains=query) | Q(description__icontains=query)).order_by('-published_date')[:10]),
        ]
    return render(request, 'search_results.html', {'query': query, 'results': results})


def newsletter_submit(request):
    if request.method == 'POST':
        form = NewsletterSignupForm(request.POST)
        if form.is_valid():
            NewsletterSubscriber.objects.update_or_create(email=form.cleaned_data['email'], defaults={'is_active': True})
            messages.success(request, 'Thanks for subscribing to market updates!')
    return redirect('home')


def about(request):
    return render(request, 'about.html')


def contact_view(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            ContactMessage.objects.create(name=form.cleaned_data['name'], email=form.cleaned_data['email'], subject=form.cleaned_data['subject'], message=form.cleaned_data['message'])
            messages.success(request, 'Your message has been sent successfully.')
            return redirect('contact')
    else:
        form = ContactForm()
    return render(request, 'contact.html', {'form': form})


def register(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Registration successful.')
            return redirect(_safe_auth_redirect(request, 'profile'))
    else:
        form = RegistrationForm()
    return render(request, 'register.html', {
        'form': form,
        'next': request.POST.get('next') or request.GET.get('next', ''),
    })


def login_view(request):
    if request.method == 'POST':
        form = PortalAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            request.session.set_expiry(
                settings.SESSION_COOKIE_AGE if request.POST.get('remember_me') else 0
            )
            messages.success(request, 'You are now logged in.')
            return redirect(_safe_auth_redirect(request, 'profile'))
    else:
        form = PortalAuthenticationForm()
    return render(request, 'login.html', {
        'form': form,
        'next': request.POST.get('next') or request.GET.get('next', ''),
    })


def legacy_login_redirect(request):
    destination = reverse('login')
    if request.META.get('QUERY_STRING'):
        destination += '?' + request.META['QUERY_STRING']
    return redirect(destination)


def _safe_auth_redirect(request, fallback):
    destination = request.POST.get('next') or request.GET.get('next')
    if destination and url_has_allowed_host_and_scheme(
        destination, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return destination
    return redirect(fallback).url


@login_required
def profile(request):
    return render(request, 'profile.html', {'user': request.user})


@login_required
def bookmarks(request):
    items = Bookmark.objects.filter(user=request.user).select_related('content_type')
    return render(request, 'bookmarks.html', {'items': items})


@login_required
def toggle_bookmark(request, model, slug):
    if model == 'news':
        obj = get_object_or_404(News, slug=slug)
    elif model == 'analysis':
        obj = get_object_or_404(Analysis, slug=slug)
    elif model == 'education':
        obj = get_object_or_404(EducationalArticle, slug=slug)
    else:
        return redirect('home')
    content_type = ContentType.objects.get_for_model(obj)
    bookmark, created = Bookmark.objects.get_or_create(user=request.user, content_type=content_type, object_id=obj.pk)
    if created:
        messages.success(request, 'Article saved to bookmarks.')
    else:
        bookmark.delete()
        messages.info(request, 'Bookmark removed.')
    return redirect(request.META.get('HTTP_REFERER', 'home'))


def handler404(request, exception):
    return render(request, '404.html', status=404)


def handler403(request, exception):
    return render(request, '403.html', status=403)


def handler500(request):
    return render(request, '500.html', status=500)
