from .models import MarketSummary, News
from django.utils import timezone
from datetime import timedelta

def market_context(request):
    summary = MarketSummary.objects.filter(
        source='Nepal Stock Exchange API',
        date__gte=timezone.now() - timedelta(hours=24),
    ).order_by('-date').first()
    breaking = News.objects.filter(
        is_published=True, is_verified=True, is_breaking=True
    ).order_by('-published_date')[:3]
    return {'market_summary': summary, 'breaking_news': breaking}
