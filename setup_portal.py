import os
from pathlib import Path

base = Path(__file__).resolve().parent

files = {
    "requirements.txt": "Django==5.2.3\npillow==10.4.0\n",
    "share_market_hub/settings.py": '''import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-local-development-key-change-before-deploy',
)
DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() in {'true', '1', 'yes'}
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get(
        'DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1'
    ).split(',')
    if host.strip()
]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    'news',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'share_market_hub.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'news.context_processors.market_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'share_market_hub.wsgi.application'

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kathmandu'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
LOGIN_REDIRECT_URL = 'profile'
LOGOUT_REDIRECT_URL = 'home'
''',
    "share_market_hub/urls.py": '''from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('news.urls')),
    path('accounts/', include('django.contrib.auth.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
''',
    "news/__init__.py": "",
    "news/apps.py": '''from django.apps import AppConfig

class NewsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'news'
''',
    "news/context_processors.py": '''from .models import MarketSummary, News

def market_context(request):
    summary = MarketSummary.objects.order_by('-date').first()
    breaking = News.objects.filter(is_published=True, is_breaking=True).order_by('-published_date')[:3]
    return {'market_summary': summary, 'breaking_news': breaking}
''',
    "news/forms.py": '''from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')


class ContactForm(forms.Form):
    name = forms.CharField(max_length=120)
    email = forms.EmailField()
    subject = forms.CharField(max_length=200)
    message = forms.CharField(widget=forms.Textarea(attrs={'rows': 5}))


class NewsletterSignupForm(forms.Form):
    email = forms.EmailField(widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email Address'}))


class CommentForm(forms.Form):
    comment = forms.CharField(widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Write your comment...'}))
''',
    "news/models.py": '''from django.contrib.auth.models import User
from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    category_type = models.CharField(max_length=30, default='news')

    def __str__(self):
        return self.name


class BaseArticle(models.Model):
    title = models.CharField(max_length=220)
    slug = models.SlugField(unique=True)
    category = models.ForeignKey('Category', on_delete=models.SET_NULL, null=True, blank=True, related_name='%(class)s_related')
    image = models.URLField(max_length=500, blank=True)
    summary = models.TextField()
    content = models.TextField()
    author = models.CharField(max_length=120, default='Market Desk')
    published_date = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    is_featured = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)
    views = models.PositiveIntegerField(default=0)
    tags = models.CharField(max_length=255, blank=True)

    class Meta:
        abstract = True

    def __str__(self):
        return self.title


class News(BaseArticle):
    featured_image = models.URLField(max_length=500, blank=True)
    is_breaking = models.BooleanField(default=False)
    comments = GenericRelation('Comment', related_query_name='news_comment')
    bookmarks = GenericRelation('Bookmark', related_query_name='news_bookmark')

    def get_absolute_url(self):
        return reverse('news_detail', args=[str(self.slug)])


class Analysis(BaseArticle):
    comments = GenericRelation('Comment', related_query_name='analysis_comment')
    bookmarks = GenericRelation('Bookmark', related_query_name='analysis_bookmark')

    def get_absolute_url(self):
        return reverse('analysis_detail', args=[str(self.slug)])


class EducationalArticle(BaseArticle):
    comments = GenericRelation('Comment', related_query_name='education_comment')
    bookmarks = GenericRelation('Bookmark', related_query_name='education_bookmark')

    def get_absolute_url(self):
        return reverse('education_detail', args=[str(self.slug)])


class Video(models.Model):
    title = models.CharField(max_length=220)
    slug = models.SlugField(unique=True)
    thumbnail = models.URLField(max_length=500, blank=True)
    video_url = models.URLField(max_length=500)
    description = models.TextField()
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name='videos')
    published_date = models.DateTimeField(default=timezone.now)
    views = models.PositiveIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('video_detail', args=[str(self.slug)])


class Company(models.Model):
    name = models.CharField(max_length=150)
    symbol = models.CharField(max_length=20, unique=True)
    sector = models.CharField(max_length=80)
    logo = models.URLField(max_length=500, blank=True)
    description = models.TextField(blank=True)
    current_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    price_change = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    percentage_change = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    market_cap = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    eps = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    pe_ratio = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    book_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    roe = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    dividend = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_featured = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('company_detail', args=[str(self.symbol)])


class MarketSummary(models.Model):
    nepse_index = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    nepse_change = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    nepse_percentage = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    sensitive_index = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sensitive_change = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sensitive_percentage = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    turnover = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    transactions = models.PositiveIntegerField(default=0)
    volume = models.PositiveIntegerField(default=0)
    market_cap = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    date = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f'{self.nepse_index} / {self.date}'


class MarketHistory(models.Model):
    date = models.DateField()
    nepse_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    turnover = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    volume = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['date']

    def __str__(self):
        return f'{self.date}: {self.nepse_value}'


class IPO(models.Model):
    company = models.CharField(max_length=150)
    issue_name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    opening_date = models.DateField()
    closing_date = models.DateField()
    price_per_share = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_units = models.PositiveIntegerField(default=0)
    minimum_units = models.PositiveIntegerField(default=0)
    maximum_units = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=50, default='Upcoming')
    description = models.TextField(blank=True)
    prospectus = models.URLField(max_length=500, blank=True)

    def __str__(self):
        return self.issue_name

    def get_absolute_url(self):
        return reverse('ipo_detail', args=[str(self.slug)])


class Dividend(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='dividends')
    fiscal_year = models.CharField(max_length=20)
    cash_dividend = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    bonus_share = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    right_share = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    book_closure_date = models.DateField(null=True, blank=True)
    agm_date = models.DateField(null=True, blank=True)
    announcement_date = models.DateField(default=timezone.now)
    status = models.CharField(max_length=30, default='Announced')

    def __str__(self):
        return f'{self.company.name} {self.fiscal_year}'


class MarketEvent(models.Model):
    EVENT_TYPES = [('IPO Opening', 'IPO Opening'), ('IPO Closing', 'IPO Closing'), ('AGM', 'AGM'), ('Book Closure', 'Book Closure'), ('Dividend Announcement', 'Dividend Announcement'), ('Financial Report', 'Financial Report'), ('Other', 'Other')]
    title = models.CharField(max_length=200)
    event_type = models.CharField(max_length=60, choices=EVENT_TYPES, default='Other')
    date = models.DateField()
    description = models.TextField(blank=True)

    def __str__(self):
        return self.title


class Bookmark(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookmarks')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('user', 'content_type', 'object_id')


class Comment(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='comments')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    comment = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    approved = models.BooleanField(default=True)


class NewsletterSubscriber(models.Model):
    email = models.EmailField(unique=True)
    subscribed_at = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)


class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    is_read = models.BooleanField(default=False)
''',
    "news/admin.py": '''from django.contrib import admin
from .models import Analysis, Category, Company, ContactMessage, Dividend, EducationalArticle, IPO, MarketEvent, MarketHistory, MarketSummary, News, NewsletterSubscriber, Video, Comment

admin.site.register(Category)
admin.site.register(News)
admin.site.register(Analysis)
admin.site.register(EducationalArticle)
admin.site.register(Video)
admin.site.register(Company)
admin.site.register(MarketSummary)
admin.site.register(MarketHistory)
admin.site.register(IPO)
admin.site.register(Dividend)
admin.site.register(MarketEvent)
admin.site.register(Comment)
admin.site.register(NewsletterSubscriber)
admin.site.register(ContactMessage)
''',
    "news/views.py": '''import json
from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .forms import CommentForm, ContactForm, NewsletterSignupForm, RegistrationForm
from .models import Analysis, Bookmark, Comment, Company, ContactMessage, Dividend, EducationalArticle, IPO, MarketEvent, MarketHistory, MarketSummary, News, NewsletterSubscriber, Video


def home(request):
    summary = MarketSummary.objects.order_by('-date').first() or MarketSummary(nepse_index=2650.32, nepse_change=25.45, nepse_percentage=0.97, sensitive_index=2190.18, sensitive_change=18.75, sensitive_percentage=0.86, turnover=7586400000, transactions=14520, volume=5340120, market_cap=3445000000000, date=timezone.now())
    history = list(MarketHistory.objects.order_by('date')[:12])
    news = News.objects.filter(is_published=True).order_by('-published_date')
    featured_news = list(news.filter(is_featured=True)[:3])
    if not featured_news:
        featured_news = list(news[:3])
    breaking = list(news.filter(is_breaking=True)[:3])
    latest_news = list(news[:6])
    analysis = list(Analysis.objects.filter(is_published=True).order_by('-published_date')[:4])
    companies = list(Company.objects.order_by('-market_cap')[:6])
    open_ipos = list(IPO.objects.order_by('-opening_date')[:4])
    dividends = list(Dividend.objects.select_related('company').order_by('-announcement_date')[:4])
    trending = list(news.order_by('-views')[:5])
    education = list(EducationalArticle.objects.filter(is_published=True).order_by('-published_date')[:4])
    videos = list(Video.objects.filter(is_published=True).order_by('-published_date')[:4])
    events = list(MarketEvent.objects.order_by('date')[:5])
    chart_labels = [item.date.strftime('%b %d') for item in history]
    chart_values = [float(item.nepse_value) for item in history]
    return render(request, 'home.html', {
        'summary': summary,
        'featured_news': featured_news,
        'breaking': breaking,
        'latest_news': latest_news,
        'analysis': analysis,
        'companies': companies,
        'open_ipos': open_ipos,
        'dividends': dividends,
        'trending': trending,
        'education': education,
        'videos': videos,
        'events': events,
        'newsletter_form': NewsletterSignupForm(),
        'chart_labels': json.dumps(chart_labels),
        'chart_values': json.dumps(chart_values),
    })


def news_list(request):
    queryset = News.objects.filter(is_published=True).order_by('-published_date')
    query = request.GET.get('q', '')
    if query:
        queryset = queryset.filter(Q(title__icontains=query) | Q(summary__icontains=query) | Q(content__icontains=query))
    return render(request, 'news_list.html', {'news': queryset, 'query': query})


def news_detail(request, slug):
    article = get_object_or_404(News, slug=slug, is_published=True)
    article.views += 1
    article.save(update_fields=['views'])
    related = News.objects.filter(is_published=True).exclude(id=article.id).order_by('-published_date')[:5]
    comments = Comment.objects.filter(content_type=ContentType.objects.get_for_model(article), object_id=article.id).order_by('-created_at')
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
    items = Analysis.objects.filter(is_published=True).order_by('-published_date')
    return render(request, 'analysis_list.html', {'items': items, 'page_title': 'Market Analysis'})


def analysis_detail(request, slug):
    item = get_object_or_404(Analysis, slug=slug, is_published=True)
    item.views += 1
    item.save(update_fields=['views'])
    return render(request, 'analysis_detail.html', {'item': item})


def technical_analysis(request):
    items = Analysis.objects.filter(is_published=True).order_by('-published_date')
    return render(request, 'analysis_list.html', {'items': items, 'page_title': 'Technical Analysis'})


def fundamental_analysis(request):
    items = Analysis.objects.filter(is_published=True).order_by('-published_date')
    return render(request, 'analysis_list.html', {'items': items, 'page_title': 'Fundamental Analysis'})


def company_list(request):
    q = request.GET.get('q', '')
    queryset = Company.objects.all()
    if q:
        queryset = queryset.filter(Q(name__icontains=q) | Q(symbol__icontains=q) | Q(sector__icontains=q))
    return render(request, 'company_list.html', {'companies': queryset.order_by('-market_cap'), 'query': q})


def company_detail(request, symbol):
    company = get_object_or_404(Company, symbol=symbol)
    company_news = News.objects.filter(is_published=True, title__icontains=company.name).order_by('-published_date')[:3]
    return render(request, 'company_detail.html', {'company': company, 'company_news': company_news})


def ipo_list(request):
    items = IPO.objects.order_by('opening_date')
    return render(request, 'ipo_list.html', {'items': items})


def ipo_detail(request, slug):
    item = get_object_or_404(IPO, slug=slug)
    return render(request, 'ipo_detail.html', {'item': item})


def dividend_list(request):
    items = Dividend.objects.select_related('company').order_by('-announcement_date')
    return render(request, 'dividend_list.html', {'items': items, 'companies': Company.objects.all(), 'years': Dividend.objects.values_list('fiscal_year', flat=True).distinct()})


def market_calendar(request):
    events = MarketEvent.objects.order_by('date')
    return render(request, 'calendar.html', {'events': events})


def education_list(request):
    items = EducationalArticle.objects.filter(is_published=True).order_by('-published_date')
    return render(request, 'education_list.html', {'items': items})


def education_detail(request, slug):
    item = get_object_or_404(EducationalArticle, slug=slug, is_published=True)
    item.views += 1
    item.save(update_fields=['views'])
    return render(request, 'education_detail.html', {'item': item})


def video_list(request):
    items = Video.objects.filter(is_published=True).order_by('-published_date')
    return render(request, 'video_list.html', {'items': items})


def video_detail(request, slug):
    item = get_object_or_404(Video, slug=slug, is_published=True)
    item.views += 1
    item.save(update_fields=['views'])
    return render(request, 'video_detail.html', {'item': item})


def search(request):
    query = request.GET.get('q', '').strip()
    results = []
    if query:
        results = [
            ('News', News.objects.filter(is_published=True).filter(Q(title__icontains=query) | Q(summary__icontains=query)).order_by('-published_date')[:10]),
            ('Companies', Company.objects.filter(Q(name__icontains=query) | Q(symbol__icontains=query) | Q(sector__icontains=query))[:10]),
            ('Analysis', Analysis.objects.filter(is_published=True).filter(Q(title__icontains=query) | Q(summary__icontains=query)).order_by('-published_date')[:10]),
            ('IPO', IPO.objects.filter(Q(issue_name__icontains=query) | Q(company__icontains=query))[:10]),
            ('Dividend', Dividend.objects.filter(Q(company__name__icontains=query) | Q(fiscal_year__icontains=query))[:10]),
            ('Education', EducationalArticle.objects.filter(is_published=True).filter(Q(title__icontains=query) | Q(summary__icontains=query)).order_by('-published_date')[:10]),
            ('Videos', Video.objects.filter(is_published=True).filter(Q(title__icontains=query) | Q(description__icontains=query)).order_by('-published_date')[:10]),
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
            return redirect('profile')
    else:
        form = RegistrationForm()
    return render(request, 'register.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                messages.success(request, 'You are now logged in.')
                return redirect('profile')
    else:
        form = AuthenticationForm()
    return render(request, 'login.html', {'form': form})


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
''',
    "news/urls.py": '''from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('news/', views.news_list, name='news_list'),
    path('news/<slug:slug>/', views.news_detail, name='news_detail'),
    path('analysis/', views.analysis_list, name='analysis_list'),
    path('analysis/<slug:slug>/', views.analysis_detail, name='analysis_detail'),
    path('technical-analysis/', views.technical_analysis, name='technical_analysis'),
    path('fundamental-analysis/', views.fundamental_analysis, name='fundamental_analysis'),
    path('companies/', views.company_list, name='company_list'),
    path('companies/<str:symbol>/', views.company_detail, name='company_detail'),
    path('ipo/', views.ipo_list, name='ipo_list'),
    path('ipo/<slug:slug>/', views.ipo_detail, name='ipo_detail'),
    path('dividend/', views.dividend_list, name='dividend_list'),
    path('calendar/', views.market_calendar, name='market_calendar'),
    path('education/', views.education_list, name='education_list'),
    path('education/<slug:slug>/', views.education_detail, name='education_detail'),
    path('videos/', views.video_list, name='video_list'),
    path('videos/<slug:slug>/', views.video_detail, name='video_detail'),
    path('search/', views.search, name='search'),
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('profile/', views.profile, name='profile'),
    path('bookmarks/', views.bookmarks, name='bookmarks'),
    path('bookmark/<str:model>/<slug:slug>/', views.toggle_bookmark, name='toggle_bookmark'),
    path('contact/', views.contact_view, name='contact'),
    path('about/', views.about, name='about'),
    path('newsletter/', views.newsletter_submit, name='newsletter_submit'),
]
''',
    "news/management/__init__.py": "",
    "news/management/commands/__init__.py": "",
    "news/management/commands/load_demo_data.py": '''from datetime import date, timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from news.models import Analysis, Category, Company, Dividend, EducationalArticle, IPO, MarketEvent, MarketHistory, MarketSummary, News, NewsletterSubscriber, Video

class Command(BaseCommand):
    help = 'Load demo data for Share Market Analysis Hub.'

    def handle(self, *args, **options):
        Category.objects.all().delete()
        News.objects.all().delete()
        Analysis.objects.all().delete()
        EducationalArticle.objects.all().delete()
        Video.objects.all().delete()
        Company.objects.all().delete()
        IPO.objects.all().delete()
        Dividend.objects.all().delete()
        MarketEvent.objects.all().delete()
        MarketHistory.objects.all().delete()
        MarketSummary.objects.all().delete()
        NewsletterSubscriber.objects.all().delete()

        categories = {
            'news': Category.objects.create(name='NEPSE', slug='nepse'),
            'banking': Category.objects.create(name='Banking', slug='banking'),
            'business': Category.objects.create(name='Business', slug='business'),
            'analysis': Category.objects.create(name='Technical Analysis', slug='technical-analysis', category_type='analysis'),
            'education': Category.objects.create(name='Education', slug='education', category_type='education'),
            'video': Category.objects.create(name='Video', slug='video', category_type='video'),
        }

        companies = [
            Company(name='NABIL', symbol='NABIL', sector='Banking', logo='https://images.unsplash.com/photo-1559526324-4b87b5e36e44?auto=format&fit=crop&w=100&q=80', description='Leading private bank', current_price=836.40, price_change=18.25, percentage_change=2.23, market_cap=134000000000, eps=48.50, pe_ratio=17.25, book_value=435.80, roe=18.40, dividend=30.00, is_featured=True),
            Company(name='NICA', symbol='NICA', sector='Banking', logo='https://images.unsplash.com/photo-1559526324-4b87b5e36e44?auto=format&fit=crop&w=100&q=80', description='Credit and commerce bank', current_price=432.10, price_change=-6.80, percentage_change=-1.55, market_cap=94200000000, eps=31.60, pe_ratio=13.65, book_value=260.60, roe=15.10, dividend=18.00),
            Company(name='NLIC', symbol='NLIC', sector='Insurance', logo='https://images.unsplash.com/photo-1579621970795-87facc2f976d?auto=format&fit=crop&w=100&q=80', description='Life insurance leader', current_price=645.50, price_change=12.20, percentage_change=1.93, market_cap=118000000000, eps=35.40, pe_ratio=18.23, book_value=298.10, roe=14.90, dividend=22.00),
            Company(name='EBL', symbol='EBL', sector='Banking', logo='https://images.unsplash.com/photo-1559526324-4b87b5e36e44?auto=format&fit=crop&w=100&q=80', description='Everest Bank', current_price=588.90, price_change=9.70, percentage_change=1.68, market_cap=101000000000, eps=34.10, pe_ratio=17.28, book_value=330.20, roe=16.30, dividend=26.00),
            Company(name='SANIMA', symbol='SANIMA', sector='Banking', logo='https://images.unsplash.com/photo-1559526324-4b87b5e36e44?auto=format&fit=crop&w=100&q=80', description='Sanima Bank', current_price=318.70, price_change=5.10, percentage_change=1.63, market_cap=76200000000, eps=18.80, pe_ratio=16.95, book_value=185.20, roe=14.50, dividend=15.50),
            Company(name='SHIVM', symbol='SHIVM', sector='Manufacturing', logo='https://images.unsplash.com/photo-1504307651254-35680f356dfd?auto=format&fit=crop&w=100&q=80', description='Cement manufacturer', current_price=286.60, price_change=7.40, percentage_change=2.65, market_cap=70500000000, eps=16.20, pe_ratio=17.69, book_value=119.00, roe=13.60, dividend=19.00),
        ]
        Company.objects.bulk_create(companies)

        for company in Company.objects.all()[:5]:
            Dividend.objects.create(company=company, fiscal_year='FY2081', cash_dividend=company.dividend, bonus_share=10 if company.symbol != 'NICA' else 0, right_share=0, book_closure_date=date.today()-timedelta(days=45), agm_date=date.today()+timedelta(days=22), announcement_date=date.today()-timedelta(days=15), status='Announced')
            IPO.objects.create(company=company.name, issue_name=f'{company.name} IPO', slug=f'{company.symbol.lower()}-ipo', opening_date=date.today()+timedelta(days=15), closing_date=date.today()+timedelta(days=25), price_per_share=company.current_price, total_units=5000000, minimum_units=10, maximum_units=500, status='Upcoming', description='Demo IPO data', prospectus='https://example.com')

        MarketSummary.objects.create(nepse_index=2650.32, nepse_change=25.45, nepse_percentage=0.97, sensitive_index=2190.18, sensitive_change=18.75, sensitive_percentage=0.86, turnover=7586400000, transactions=14520, volume=5340120, market_cap=3445000000000, date=timezone.now())
        for i in range(12):
            MarketHistory.objects.create(date=date.today()-timedelta(days=11-i), nepse_value=2500+(i*12), turnover=5000000000+(i*20000000), volume=300000+(i*10000))

        for idx, title in enumerate([
            'NEPSE gains as banking and infrastructure stocks recover',
            'Banking sector outlook improves on credit demand',
            'IPO appetite remains strong across select listings',
            'Hydropower names extend gains amid market optimism',
            'Insurance stocks show resilience despite rate pressures',
            'Retail participation climbs as investor confidence improves',
        ], 1):
            News.objects.create(title=title, slug=f'news-{idx}', category=categories['news'], featured_image='https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?auto=format&fit=crop&w=1200&q=80', image='https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?auto=format&fit=crop&w=1200&q=80', summary='Market summary text', content='Detailed market article content for demo purposes.', author='Market Desk', published_date=timezone.now()-timedelta(days=idx), is_featured=idx <= 3, is_breaking=idx == 1, is_published=True, views=1000+idx*50, tags='NEPSE, market')

        for idx, title in enumerate([
            'Technical outlook: support and resistance levels',
            'Fundamental snapshot: earnings quality in banking',
            'MACD momentum stays positive across mid caps',
            'Breakout watch: key names near critical thresholds',
            'EPS and ROE quality among Nepal’s leading companies',
        ], 1):
            Analysis.objects.create(title=title, slug=f'analysis-{idx}', category=categories['analysis'], image='https://images.unsplash.com/photo-1559526324-4b87b5e36e44?auto=format&fit=crop&w=1200&q=80', summary='Analysis summary', content='Detailed analysis content.', author='Research Team', published_date=timezone.now()-timedelta(days=idx), views=800+idx*40, tags='analysis', is_published=True)

        for idx, title in enumerate([
            'What is NEPSE?',
            'What is an IPO?',
            'What is a Demat Account?',
            'What is EPS?',
            'What is P/E Ratio?',
        ], 1):
            EducationalArticle.objects.create(title=title, slug=f'education-{idx}', category=categories['education'], image='https://images.unsplash.com/photo-1520607162513-77705c0f0d4a?auto=format&fit=crop&w=1200&q=80', summary='Education summary', content='Educational content for demo purposes.', author='Market Education', published_date=timezone.now()-timedelta(days=idx), views=600+idx*30, tags='education', is_published=True)

        for idx, title in enumerate([
            'NEPSE Market Update',
            'Banking Sector Analysis',
            'IPO Opportunities Explained',
            'Technical Setup for Traders',
        ], 1):
            Video.objects.create(title=title, slug=f'video-{idx}', thumbnail='https://images.unsplash.com/photo-1579621970795-87facc2f976d?auto=format&fit=crop&w=1200&q=80', video_url='https://www.youtube.com/watch?v=ysz5S6PUM-U', description='Demo video description.', category=categories['video'], published_date=timezone.now()-timedelta(days=idx), views=1200+idx*50, is_published=True)

        for title, event_type, date_value in [
            ('NABIL IPO Opening', 'IPO Opening', date.today()+timedelta(days=10)),
            ('NLIC AGM', 'AGM', date.today()+timedelta(days=20)),
            ('Dividend Announcement', 'Dividend Announcement', date.today()+timedelta(days=12)),
            ('Book Closure', 'Book Closure', date.today()+timedelta(days=30)),
            ('Quarterly Financial Report', 'Financial Report', date.today()+timedelta(days=40)),
        ]:
            MarketEvent.objects.create(title=title, event_type=event_type, date=date_value, description='Demo market event')

        NewsletterSubscriber.objects.create(email='demo@example.com', is_active=True)
        self.stdout.write(self.style.SUCCESS('Demo market data loaded successfully.'))
''',
    "templates/base.html": '''{% load static %}
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="Share Market Analysis Hub | News, IPO, analysis and education.">
  <title>{% block title %}Share Market Analysis Hub{% endblock %}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css">
  <link rel="stylesheet" href="{% static 'css/style.css' %}">
</head>
<body>
  <header>
    <div class="top-header">
      <div class="container d-flex align-items-center justify-content-between flex-wrap gap-3 py-2">
        <div class="brand-wrap d-flex align-items-center gap-2">
          <div class="brand-mark"><i class="bi bi-graph-up-arrow"></i></div>
          <span class="fw-bold text-white">Share Market Analysis Hub</span>
        </div>
        <div class="d-flex align-items-center gap-3 flex-wrap justify-content-end">
          <form class="d-flex align-items-center" action="{% url 'search' %}" method="get">
            <input class="form-control form-control-sm search-box" type="text" name="q" value="{{ request.GET.q|default:'' }}" placeholder="Search...">
          </form>
          <span class="market-status text-white-50">Market Status: <span class="text-success fw-semibold">Open</span></span>
          {% if user.is_authenticated %}
            <a href="{% url 'profile' %}" class="text-white text-decoration-none">Profile</a>
            <a href="{% url 'bookmarks' %}" class="text-white text-decoration-none">Bookmarks</a>
            <a href="{% url 'logout' %}" class="text-white text-decoration-none">Logout</a>
          {% else %}
            <a href="{% url 'login' %}" class="text-white text-decoration-none">Login</a>
            <a href="{% url 'register' %}" class="text-white text-decoration-none">Register</a>
          {% endif %}
        </div>
      </div>
    </div>

    <nav class="navbar navbar-expand-lg navbar-dark bg-green shadow-sm sticky-top">
      <div class="container">
        <a class="navbar-brand fw-bold" href="{% url 'home' %}">SMAH</a>
        <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#mainNav">
          <span class="navbar-toggler-icon"></span>
        </button>
        <div class="collapse navbar-collapse" id="mainNav">
          <ul class="navbar-nav mx-auto gap-lg-2">
            <li class="nav-item"><a class="nav-link" href="{% url 'home' %}">Home</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'news_list' %}">Market News</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'analysis_list' %}">Analysis</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'company_list' %}">Companies</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'ipo_list' %}">IPO</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'dividend_list' %}">Dividend</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'technical_analysis' %}">Technical Analysis</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'fundamental_analysis' %}">Fundamental Analysis</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'education_list' %}">Education</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'video_list' %}">Videos</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'about' %}">About</a></li>
            <li class="nav-item"><a class="nav-link" href="{% url 'contact' %}">Contact</a></li>
          </ul>
        </div>
      </div>
    </nav>

    <div class="ticker-bar">
      <div class="container">
        <div class="ticker-wrap">
          <span class="ticker-label">NEPSE</span>
          <span class="ticker-item">Sensitive Index: <strong>{{ market_summary.sensitive_index|default:0|floatformat:2 }}</strong></span>
          <span class="ticker-item">Turnover: <strong>{{ market_summary.turnover|default:0|floatformat:0 }}</strong></span>
          <span class="ticker-item">Volume: <strong>{{ market_summary.volume|default:0|floatformat:0 }}</strong></span>
          <span class="ticker-item">Transactions: <strong>{{ market_summary.transactions|default:0 }}</strong></span>
        </div>
      </div>
    </div>
  </header>

  {% if messages %}
    <div class="container mt-3">
      {% for message in messages %}
        <div class="alert alert-{{ message.tags|default:'info' }} alert-dismissible fade show" role="alert">
          {{ message }}
          <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        </div>
      {% endfor %}
    </div>
  {% endif %}

  <main>
    {% block content %}{% endblock %}
  </main>

  <footer class="site-footer mt-5">
    <div class="container py-5">
      <div class="row g-4">
        <div class="col-lg-4">
          <h5>Share Market Analysis Hub</h5>
          <p class="mb-0">Your Hub for Share Market News, Analysis & Insights</p>
        </div>
        <div class="col-lg-2">
          <h6>Quick Links</h6>
          <ul class="list-unstyled footer-links">
            <li><a href="{% url 'home' %}">Home</a></li>
            <li><a href="{% url 'news_list' %}">Market News</a></li>
            <li><a href="{% url 'analysis_list' %}">Analysis</a></li>
            <li><a href="{% url 'company_list' %}">Companies</a></li>
          </ul>
        </div>
        <div class="col-lg-3">
          <h6>Resources</h6>
          <ul class="list-unstyled footer-links">
            <li><a href="{% url 'about' %}">About</a></li>
            <li><a href="{% url 'contact' %}">Contact</a></li>
            <li><a href="#">Privacy Policy</a></li>
            <li><a href="#">Terms</a></li>
          </ul>
        </div>
        <div class="col-lg-3">
          <h6>Follow Us</h6>
          <div class="social-icons">
            <a href="#"><i class="bi bi-facebook"></i></a>
            <a href="#"><i class="bi bi-youtube"></i></a>
            <a href="#"><i class="bi bi-instagram"></i></a>
            <a href="#"><i class="bi bi-twitter-x"></i></a>
          </div>
        </div>
      </div>
    </div>
    <div class="footer-bottom text-center py-3">© 2026 Share Market Analysis Hub. All Rights Reserved.</div>
  </footer>

  <div class="disclaimer-bar py-3">
    <div class="container small text-center">Share Market Analysis Hub provides market information, news, analysis, and educational content for informational purposes only. Nothing on this website should be considered financial or investment advice. Users should conduct their own research and consult qualified professionals before making investment decisions.</div>
  </div>

  <button id="backToTop" class="btn btn-success back-to-top" aria-label="Back to top"><i class="bi bi-chevron-up"></i></button>

  <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <script src="{% static 'js/main.js' %}"></script>
</body>
</html>
''',
    "templates/home.html": '''{% extends 'base.html' %}
{% block title %}Share Market Analysis Hub{% endblock %}
{% block content %}
<section class="hero-section">
  <div class="container">
    <div class="row align-items-center g-4">
      <div class="col-lg-7">
        <div class="hero-copy">
          <span class="eyebrow">Market Intelligence</span>
          <h1>Share Market Analysis Hub</h1>
          <h2>Stay Updated. Analyze Smart. Invest Informed.</h2>
          <p>Get the latest share market news, company updates, IPO information, dividend announcements, market analysis, and educational insights in one place.</p>
          <div class="d-flex gap-3 flex-wrap">
            <a href="{% url 'news_list' %}" class="btn btn-primary btn-lg">Latest Market News</a>
            <a href="{% url 'analysis_list' %}" class="btn btn-outline-light btn-lg">Explore Analysis</a>
          </div>
        </div>
      </div>
      <div class="col-lg-5">
        <div class="hero-visual">
          <div class="mini-card top-card">
            <span>NEPSE</span>
            <strong>{{ summary.nepse_index|default:0|floatformat:2 }}</strong>
            <small class="text-success">▲ {{ summary.nepse_change|default:0|floatformat:2 }} ({{ summary.nepse_percentage|default:0|floatformat:2 }}%)</small>
          </div>
          <div class="mini-card bottom-card">
            <span>Market Cap</span>
            <strong>{{ summary.market_cap|default:0|floatformat:0 }}</strong>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>

<section class="container py-5">
  <div class="section-head mb-4"><h3>Market Overview</h3></div>
  <div class="row g-4">
    <div class="col-md-4 col-lg-2"><div class="market-card"><span>NEPSE Index</span><h4>{{ summary.nepse_index|default:0|floatformat:2 }}</h4><small class="text-success">▲ {{ summary.nepse_change|default:0|floatformat:2 }} ({{ summary.nepse_percentage|default:0|floatformat:2 }}%)</small></div></div>
    <div class="col-md-4 col-lg-2"><div class="market-card"><span>Sensitive Index</span><h4>{{ summary.sensitive_index|default:0|floatformat:2 }}</h4><small class="text-success">▲ {{ summary.sensitive_change|default:0|floatformat:2 }} ({{ summary.sensitive_percentage|default:0|floatformat:2 }}%)</small></div></div>
    <div class="col-md-4 col-lg-2"><div class="market-card"><span>Total Turnover</span><h4>{{ summary.turnover|default:0|floatformat:0 }}</h4></div></div>
    <div class="col-md-4 col-lg-2"><div class="market-card"><span>Total Transactions</span><h4>{{ summary.transactions|default:0 }}</h4></div></div>
    <div class="col-md-4 col-lg-2"><div class="market-card"><span>Total Volume</span><h4>{{ summary.volume|default:0|floatformat:0 }}</h4></div></div>
    <div class="col-md-4 col-lg-2"><div class="market-card"><span>Market Capitalization</span><h4>{{ summary.market_cap|default:0|floatformat:0 }}</h4></div></div>
  </div>
</section>

<section class="container py-5 chart-section">
  <div class="section-head d-flex justify-content-between align-items-center mb-4">
    <h3>NEPSE Market Performance</h3>
    <div class="chart-filters btn-group">
      <button type="button" class="btn btn-sm btn-outline-success active">1D</button>
      <button type="button" class="btn btn-sm btn-outline-success">1W</button>
      <button type="button" class="btn btn-sm btn-outline-success">1M</button>
      <button type="button" class="btn btn-sm btn-outline-success">3M</button>
      <button type="button" class="btn btn-sm btn-outline-success">6M</button>
      <button type="button" class="btn btn-sm btn-outline-success">1Y</button>
    </div>
  </div>
  <div class="chart-shell"><canvas id="nepseChart"></canvas></div>
</section>

<section class="breaking-news-bar">
  <div class="container d-flex align-items-center gap-3 flex-wrap py-3">
    <span class="breaking-badge">🔴 BREAKING</span>
    <div class="breaking-text">
      {% for item in breaking %}<span>{{ item.title }}</span>{% empty %}<span>Latest Nepal share market updates and important announcements...</span>{% endfor %}
    </div>
  </div>
</section>

<section class="container py-5">
  <div class="section-head mb-4"><h3>Featured News</h3></div>
  <div class="row g-4">
    <div class="col-lg-7">
      {% for item in featured_news|slice:':1' %}
      <article class="featured-card">
        <img src="{{ item.featured_image|default:item.image }}" alt="{{ item.title }}">
        <div class="featured-body">
          <span class="badge badge-green">{{ item.category.name }}</span>
          <h4>{{ item.title }}</h4>
          <p>{{ item.summary }}</p>
          <div class="meta-row small text-muted d-flex gap-3">
            <span>{{ item.author }}</span>
            <span>{{ item.published_date|date:'M d, Y' }}</span>
            <span>{{ item.views }} views</span>
          </div>
          <a href="{% url 'news_detail' item.slug %}" class="btn btn-primary mt-3">Read More</a>
        </div>
      </article>
      {% endfor %}
    </div>
    <div class="col-lg-5">
      <div class="row g-3">
        {% for item in featured_news|slice:'1:' %}
        <div class="col-12"><article class="mini-story"><img src="{{ item.featured_image|default:item.image }}" alt="{{ item.title }}"><div><span class="badge badge-green">{{ item.category.name }}</span><h5>{{ item.title }}</h5><small>{{ item.author }} · {{ item.published_date|date:'M d, Y' }} · {{ item.views }} views</small></div></article></div>
        {% endfor %}
      </div>
    </div>
  </div>
</section>

<section class="container py-5">
  <div class="section-head d-flex justify-content-between align-items-center mb-4"><h3>Latest Market News</h3><a href="{% url 'news_list' %}" class="view-all">View All News →</a></div>
  <div class="row g-4">
    {% for item in latest_news %}
    <div class="col-md-6 col-xl-4"><article class="news-card h-100"><img src="{{ item.featured_image|default:item.image }}" alt="{{ item.title }}"><div class="news-body"><span class="badge badge-green">{{ item.category.name }}</span><h5>{{ item.title }}</h5><p>{{ item.summary }}</p><div class="meta-row small text-muted d-flex justify-content-between"><span>{{ item.author }}</span><span>{{ item.published_date|date:'M d, Y' }}</span></div><div class="meta-row mt-2 small text-muted d-flex justify-content-between"><span>{{ item.views }} views</span><a href="{% url 'news_detail' item.slug %}">Read More</a></div></div></article></div>
    {% endfor %}
  </div>
</section>

<section class="container py-5">
  <div class="section-head mb-4"><h3>Market Analysis</h3></div>
  <div class="row g-4">
    {% for item in analysis %}
    <div class="col-md-6 col-xl-3"><article class="news-card h-100"><img src="{{ item.image }}" alt="{{ item.title }}"><div class="news-body"><span class="badge badge-green">{{ item.category.name }}</span><h5>{{ item.title }}</h5><p>{{ item.summary }}</p><div class="meta-row small text-muted d-flex justify-content-between"><span>{{ item.author }}</span><span>{{ item.published_date|date:'M d, Y' }}</span></div><div class="meta-row mt-2 small text-muted d-flex justify-content-between"><span>{{ item.views }} views</span><a href="{% url 'analysis_detail' item.slug %}">Read More</a></div></div></article></div>
    {% endfor %}
  </div>
</section>

<section class="container py-5"><div class="section-head mb-4"><h3>Top Companies</h3></div><div class="row g-4">{% for company in companies %}<div class="col-md-6 col-xl-4"><div class="company-card h-100"><div class="d-flex align-items-center justify-content-between"><div class="d-flex align-items-center gap-3"><img class="company-logo" src="{{ company.logo }}" alt="{{ company.name }}"><div><h5>{{ company.name }}</h5><small>{{ company.symbol }}</small></div></div><span class="badge {% if company.percentage_change >= 0 %}bg-success{% else %}bg-danger{% endif %}">{{ company.percentage_change }}%</span></div><div class="company-metrics"><div><span>Current Price</span><strong>{{ company.current_price|floatformat:2 }}</strong></div><div><span>Market Cap</span><strong>{{ company.market_cap|floatformat:0 }}</strong></div></div><a class="btn btn-outline-success w-100 mt-3" href="{% url 'company_detail' company.symbol %}">View Details</a></div></div>{% endfor %}</div></section>

<section class="container py-5"><div class="section-head mb-4"><h3>IPO Center</h3></div><div class="row g-4">{% for item in open_ipos %}<div class="col-md-6 col-xl-3"><div class="company-card h-100"><div class="d-flex justify-content-between align-items-center mb-3"><span class="badge bg-warning text-dark">{{ item.status }}</span><span>{{ item.company }}</span></div><h5>{{ item.issue_name }}</h5><ul class="list-unstyled small text-muted mb-0"><li>Opening: {{ item.opening_date }}</li><li>Closing: {{ item.closing_date }}</li><li>Price: {{ item.price_per_share }}</li><li>Total Units: {{ item.total_units }}</li></ul><a class="btn btn-outline-primary mt-3" href="{% url 'ipo_detail' item.slug %}">View Details</a></div></div>{% endfor %}</div></section>

<section class="container py-5"><div class="section-head mb-4"><h3>Dividend Updates</h3></div><div class="table-responsive"><table class="table table-light table-striped align-middle"><thead><tr><th>Company</th><th>Fiscal Year</th><th>Cash Dividend</th><th>Bonus Share</th><th>Right Share</th><th>Status</th></tr></thead><tbody>{% for item in dividends %}<tr><td>{{ item.company.name }}</td><td>{{ item.fiscal_year }}</td><td>{{ item.cash_dividend }}</td><td>{{ item.bonus_share }}</td><td>{{ item.right_share }}</td><td><span class="badge bg-success">{{ item.status }}</span></td></tr>{% endfor %}</tbody></table></div></section>

<section class="container py-5"><div class="section-head mb-4"><h3>Trending News</h3></div><ol class="trending-list">{% for item in trending %}<li><div class="d-flex justify-content-between"><span>{{ forloop.counter }}. {{ item.title }}</span><small>{{ item.views }} views</small></div></li>{% endfor %}</ol></section>

<section class="container py-5"><div class="section-head mb-4"><h3>Education Center</h3></div><div class="row g-4">{% for item in education %}<div class="col-md-6 col-xl-3"><article class="news-card h-100"><img src="{{ item.image }}" alt="{{ item.title }}"><div class="news-body"><span class="badge badge-green">{{ item.category.name }}</span><h5>{{ item.title }}</h5><p>{{ item.summary }}</p><a href="{% url 'education_detail' item.slug %}" class="btn btn-outline-success mt-3">Read More</a></div></article></div>{% endfor %}</div></section>

<section class="container py-5"><div class="section-head mb-4"><h3>Latest Videos</h3></div><div class="row g-4">{% for item in videos %}<div class="col-md-6 col-xl-3"><article class="news-card h-100"><img src="{{ item.thumbnail }}" alt="{{ item.title }}"><div class="news-body"><span class="badge bg-primary">{{ item.category.name }}</span><h5>{{ item.title }}</h5><div class="meta-row small text-muted d-flex justify-content-between"><span>{{ item.published_date|date:'M d, Y' }}</span><span>{{ item.views }} views</span></div><a href="{% url 'video_detail' item.slug %}" class="btn btn-outline-primary mt-3">Watch Video</a></div></article></div>{% endfor %}</div></section>

<section class="newsletter-section py-5">
  <div class="container"><div class="newsletter-box"><div class="row align-items-center g-4"><div class="col-lg-6"><h3>Stay Updated With the Market</h3><p>Subscribe to receive the latest market news, IPO updates, dividend announcements, and analysis.</p></div><div class="col-lg-6"><form action="{% url 'newsletter_submit' %}" method="post" class="d-flex gap-2 flex-wrap">{% csrf_token %}{{ newsletter_form.email }}<button class="btn btn-primary" type="submit">Subscribe</button></form></div></div></div></div>
</section>

<script>
const labels = {{ chart_labels|safe }};
const values = {{ chart_values|safe }};
const ctx = document.getElementById('nepseChart');
if (ctx) {
  new Chart(ctx, {
    type: 'line',
    data: {
      labels: labels,
      datasets: [{
        label: 'NEPSE Value',
        data: values,
        borderColor: '#1f8f5b',
        backgroundColor: 'rgba(31,143,91,0.12)',
        tension: 0.35,
        fill: true,
        borderWidth: 3,
        pointRadius: 0
      }]
    },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { grid: { color: 'rgba(0,0,0,0.05)' } }, x: { grid: { display: false } } } }
  });
}
</script>
{% endblock %}
''',
    "templates/news_list.html": '''{% extends 'base.html' %}
{% block title %}Market News{% endblock %}
{% block content %}
<section class="page-banner"><div class="container"><h1>Market News</h1><nav aria-label="breadcrumb"><ol class="breadcrumb"><li class="breadcrumb-item"><a href="{% url 'home' %}">Home</a></li><li class="breadcrumb-item active" aria-current="page">Market News</li></ol></nav></div></section>
<section class="container py-5"><div class="row g-4">{% for item in news %}<div class="col-md-6 col-xl-4"><article class="news-card h-100"><img src="{{ item.featured_image|default:item.image }}" alt="{{ item.title }}"><div class="news-body"><span class="badge badge-green">{{ item.category.name }}</span><h5>{{ item.title }}</h5><p>{{ item.summary }}</p><div class="meta-row small text-muted d-flex justify-content-between"><span>{{ item.author }}</span><span>{{ item.published_date|date:'M d, Y' }}</span></div><div class="meta-row mt-2 small text-muted d-flex justify-content-between"><span>{{ item.views }} views</span><a href="{% url 'news_detail' item.slug %}">Read More</a></div></div></article></div>{% empty %}<div class="col-12"><div class="empty-state">No market news available yet.</div></div>{% endfor %}</div></section>
{% endblock %}
''',
    "templates/news_detail.html": '''{% extends 'base.html' %}
{% block title %}{{ article.title }}{% endblock %}
{% block content %}
<section class="container py-5"><div class="row g-4"><div class="col-lg-8"><article class="article-box"><span class="badge badge-green mb-3">{{ article.category.name }}</span><h1>{{ article.title }}</h1><div class="article-meta d-flex flex-wrap gap-3 text-muted small mb-4"><span>By {{ article.author }}</span><span>{{ article.published_date|date:'F d, Y' }}</span><span>{{ article.views }} views</span></div><img src="{{ article.featured_image|default:article.image }}" alt="{{ article.title }}" class="img-fluid rounded mb-4"><div class="article-content">{{ article.content|linebreaksbr }}</div><div class="d-flex justify-content-between align-items-center mt-4 flex-wrap gap-3"><div class="tags">{% if article.tags %}{% for tag in article.tags.split %}<span class="badge bg-light text-dark">{{ tag }}</span>{% endfor %}{% endif %}</div><div class="share-buttons"><a href="#" class="btn btn-sm btn-outline-primary">Facebook</a><a href="#" class="btn btn-sm btn-outline-success">WhatsApp</a><a href="#" class="btn btn-sm btn-outline-dark">X</a><a href="#" class="btn btn-sm btn-outline-info">LinkedIn</a><a href="#" class="btn btn-sm btn-outline-secondary">Copy Link</a></div></div>{% if user.is_authenticated %}<div class="mt-4"><a class="btn btn-outline-success" href="{% url 'toggle_bookmark' 'news' article.slug %}">🔖 Save Article</a></div>{% endif %}</article>

<div class="article-box mt-5"><h4>Comments</h4>{% for comment in comments %}<div class="comment-item"><strong>{{ comment.user.username }}</strong><small class="text-muted d-block">{{ comment.created_at|date:'M d, Y' }}</small><p class="mb-0">{{ comment.comment }}</p></div>{% empty %}<p class="text-muted">No comments yet. Be the first to comment.</p>{% endfor %}{% if user.is_authenticated %}<form method="post" class="mt-4">{% csrf_token %}{{ comment_form.as_p }}<button type="submit" class="btn btn-primary">Submit Comment</button></form>{% else %}<p>Please <a href="{% url 'login' %}">login</a> to leave a comment.</p>{% endif %}</div></div>
<div class="col-lg-4"><div class="sidebar-box"><h5>Trending News</h5><ul class="sidebar-list">{% for item in related_articles %}<li><a href="{% url 'news_detail' item.slug %}">{{ item.title }}</a></li>{% endfor %}</ul></div><div class="sidebar-box"><h5>Latest News</h5><ul class="sidebar-list">{% for item in related_articles %}<li><a href="{% url 'news_detail' item.slug %}">{{ item.title }}</a></li>{% endfor %}</ul></div><div class="sidebar-box"><h5>Market Snapshot</h5><div class="snapshot-list"><div><span>NEPSE</span><strong>{{ market_summary.nepse_index|default:0|floatformat:2 }}</strong></div><div><span>Turnover</span><strong>{{ market_summary.turnover|default:0|floatformat:0 }}</strong></div><div><span>Volume</span><strong>{{ market_summary.volume|default:0|floatformat:0 }}</strong></div><div><span>Transactions</span><strong>{{ market_summary.transactions|default:0 }}</strong></div></div></div><div class="sidebar-box ad-box">Advertisement</div></div></div></section>
{% endblock %}
''',
    "templates/analysis_list.html": '''{% extends 'base.html' %}
{% block title %}{{ page_title|default:'Market Analysis' }}{% endblock %}
{% block content %}
<section class="page-banner"><div class="container"><h1>{{ page_title|default:'Market Analysis' }}</h1></div></section>
<section class="container py-5"><div class="row g-4">{% for item in items %}<div class="col-md-6 col-xl-4"><article class="news-card h-100"><img src="{{ item.image }}" alt="{{ item.title }}"><div class="news-body"><span class="badge badge-green">{{ item.category.name }}</span><h5>{{ item.title }}</h5><p>{{ item.summary }}</p><div class="meta-row small text-muted d-flex justify-content-between"><span>{{ item.author }}</span><span>{{ item.published_date|date:'M d, Y' }}</span></div><div class="meta-row mt-2 small text-muted d-flex justify-content-between"><span>{{ item.views }} views</span><a href="{% url 'analysis_detail' item.slug %}">Read More</a></div></div></article></div>{% empty %}<div class="col-12"><div class="empty-state">No analysis articles available.</div></div>{% endfor %}</div></section>
{% endblock %}
''',
    "templates/analysis_detail.html": '''{% extends 'base.html' %}
{% block title %}{{ item.title }}{% endblock %}
{% block content %}
<section class="container py-5"><article class="article-box"><span class="badge badge-green mb-3">{{ item.category.name }}</span><h1>{{ item.title }}</h1><div class="article-meta d-flex gap-3 text-muted small mb-4"><span>{{ item.author }}</span><span>{{ item.published_date|date:'F d, Y' }}</span><span>{{ item.views }} views</span></div><img src="{{ item.image }}" alt="{{ item.title }}" class="img-fluid rounded mb-4"><div class="article-content">{{ item.content|linebreaksbr }}</div></article></section>
{% endblock %}
''',
    "templates/company_list.html": '''{% extends 'base.html' %}{% block title %}Company Directory{% endblock %}{% block content %}<section class="page-banner"><div class="container"><h1>Company Directory</h1></div></section><section class="container py-5"><form method="get" class="row g-3 mb-4"><div class="col-md-8"><input class="form-control" name="q" value="{{ query }}" placeholder="Search companies by name, symbol or sector"></div><div class="col-md-4"><button class="btn btn-success w-100" type="submit">Search</button></div></form><div class="table-responsive"><table class="table table-light align-middle"><thead><tr><th>Company</th><th>Symbol</th><th>Sector</th><th>Current Price</th><th>Change %</th><th>Market Cap</th><th>Action</th></tr></thead><tbody>{% for company in companies %}<tr><td>{{ company.name }}</td><td>{{ company.symbol }}</td><td>{{ company.sector }}</td><td>{{ company.current_price|floatformat:2 }}</td><td class="{% if company.percentage_change >= 0 %}text-success{% else %}text-danger{% endif %}">{{ company.percentage_change }}%</td><td>{{ company.market_cap|floatformat:0 }}</td><td><a href="{% url 'company_detail' company.symbol %}" class="btn btn-sm btn-outline-success">View Details</a></td></tr>{% empty %}<tr><td colspan="7">No companies found.</td></tr>{% endfor %}</tbody></table></div></section>{% endblock %}
''',
    "templates/company_detail.html": '''{% extends 'base.html' %}{% block title %}{{ company.name }}{% endblock %}{% block content %}<section class="container py-5"><div class="row g-4"><div class="col-lg-4"><div class="company-profile p-3"><img src="{{ company.logo }}" alt="{{ company.name }}" class="company-detail-logo"><h1>{{ company.name }}</h1><p class="text-muted">{{ company.symbol }} · {{ company.sector }}</p><ul class="list-group list-group-flush"><li class="list-group-item"><strong>Current Price:</strong> {{ company.current_price|floatformat:2 }}</li><li class="list-group-item"><strong>Price Change:</strong> {{ company.price_change|floatformat:2 }}</li><li class="list-group-item"><strong>Percentage Change:</strong> {{ company.percentage_change }}%</li><li class="list-group-item"><strong>Market Capitalization:</strong> {{ company.market_cap|floatformat:0 }}</li><li class="list-group-item"><strong>EPS:</strong> {{ company.eps|floatformat:2 }}</li><li class="list-group-item"><strong>P/E Ratio:</strong> {{ company.pe_ratio|floatformat:2 }}</li><li class="list-group-item"><strong>Book Value:</strong> {{ company.book_value|floatformat:2 }}</li><li class="list-group-item"><strong>ROE:</strong> {{ company.roe|floatformat:2 }}%</li><li class="list-group-item"><strong>Dividend:</strong> {{ company.dividend|floatformat:2 }}</li></ul></div></div><div class="col-lg-8"><div class="article-box"><h3>Company Description</h3><p>{{ company.description }}</p><div class="card mt-4 p-3"><h5>Recent News</h5>{% for item in company_news %}<div class="mb-2"><a href="{% url 'news_detail' item.slug %}">{{ item.title }}</a></div>{% empty %}<p>No recent news</p>{% endfor %}</div></div></div></div></section>{% endblock %}
''',
    "templates/ipo_list.html": '''{% extends 'base.html' %}{% block title %}IPO Center{% endblock %}{% block content %}<section class="page-banner"><div class="container"><h1>IPO Center</h1></div></section><section class="container py-5"><div class="row g-4">{% for item in items %}<div class="col-md-6 col-xl-4"><div class="company-card h-100"><div class="d-flex justify-content-between align-items-center mb-3"><span class="badge bg-warning text-dark">{{ item.status }}</span><span>{{ item.company }}</span></div><h5>{{ item.issue_name }}</h5><ul class="list-unstyled small text-muted mb-0"><li>Opening Date: {{ item.opening_date }}</li><li>Closing Date: {{ item.closing_date }}</li><li>Price Per Share: {{ item.price_per_share }}</li><li>Total Units: {{ item.total_units }}</li><li>Minimum Units: {{ item.minimum_units }}</li><li>Maximum Units: {{ item.maximum_units }}</li></ul><a href="{% url 'ipo_detail' item.slug %}" class="btn btn-outline-primary mt-3">View Details</a></div></div>{% endfor %}</div></section>{% endblock %}
''',
    "templates/ipo_detail.html": '''{% extends 'base.html' %}{% block title %}{{ item.issue_name }}{% endblock %}{% block content %}<section class="container py-5"><div class="article-box"><h1>{{ item.issue_name }}</h1><div class="row g-3 mt-3"><div class="col-md-6"><strong>Company:</strong> {{ item.company }}</div><div class="col-md-6"><strong>Status:</strong> {{ item.status }}</div><div class="col-md-6"><strong>Opening Date:</strong> {{ item.opening_date }}</div><div class="col-md-6"><strong>Closing Date:</strong> {{ item.closing_date }}</div><div class="col-md-6"><strong>Issue Price:</strong> {{ item.price_per_share }}</div><div class="col-md-6"><strong>Total Units:</strong> {{ item.total_units }}</div><div class="col-md-6"><strong>Minimum Application:</strong> {{ item.minimum_units }}</div><div class="col-md-6"><strong>Maximum Application:</strong> {{ item.maximum_units }}</div></div><div class="mt-4"><h4>Description</h4><p>{{ item.description }}</p></div>{% if item.prospectus %}<a href="{{ item.prospectus }}" class="btn btn-success mt-3" target="_blank" rel="noreferrer">Prospectus</a>{% endif %}</div></section>{% endblock %}
''',
    "templates/dividend_list.html": '''{% extends 'base.html' %}{% block title %}Dividend Center{% endblock %}{% block content %}<section class="page-banner"><div class="container"><h1>Dividend Center</h1></div></section><section class="container py-5"><div class="table-responsive"><table class="table table-striped align-middle"><thead><tr><th>Company</th><th>Fiscal Year</th><th>Cash Dividend</th><th>Bonus Share</th><th>Right Share</th><th>Book Closure Date</th><th>AGM Date</th><th>Announcement Date</th><th>Status</th></tr></thead><tbody>{% for item in items %}<tr><td>{{ item.company.name }}</td><td>{{ item.fiscal_year }}</td><td>{{ item.cash_dividend }}</td><td>{{ item.bonus_share }}</td><td>{{ item.right_share }}</td><td>{{ item.book_closure_date }}</td><td>{{ item.agm_date }}</td><td>{{ item.announcement_date }}</td><td><span class="badge bg-success">{{ item.status }}</span></td></tr>{% empty %}<tr><td colspan="9">No dividend records found.</td></tr>{% endfor %}</tbody></table></div></section>{% endblock %}
''',
    "templates/calendar.html": '''{% extends 'base.html' %}{% block title %}Market Calendar{% endblock %}{% block content %}<section class="page-banner"><div class="container"><h1>Market Calendar</h1></div></section><section class="container py-5"><div class="table-responsive"><table class="table table-light"><thead><tr><th>Date</th><th>Title</th><th>Event Type</th><th>Description</th></tr></thead><tbody>{% for event in events %}<tr><td>{{ event.date }}</td><td>{{ event.title }}</td><td>{{ event.event_type }}</td><td>{{ event.description }}</td></tr>{% empty %}<tr><td colspan="4">No events scheduled.</td></tr>{% endfor %}</tbody></table></div></section>{% endblock %}
''',
    "templates/education_list.html": '''{% extends 'base.html' %}{% block title %}Education Center{% endblock %}{% block content %}<section class="page-banner"><div class="container"><h1>Education Center</h1></div></section><section class="container py-5"><div class="row g-4">{% for item in items %}<div class="col-md-6 col-xl-4"><article class="news-card h-100"><img src="{{ item.image }}" alt="{{ item.title }}"><div class="news-body"><span class="badge badge-green">{{ item.category.name }}</span><h5>{{ item.title }}</h5><p>{{ item.summary }}</p><a href="{% url 'education_detail' item.slug %}" class="btn btn-outline-success mt-3">Read More</a></div></article></div>{% endfor %}</div></section>{% endblock %}
''',
    "templates/education_detail.html": '''{% extends 'base.html' %}{% block title %}{{ item.title }}{% endblock %}{% block content %}<section class="container py-5"><article class="article-box"><span class="badge badge-green mb-3">{{ item.category.name }}</span><h1>{{ item.title }}</h1><div class="article-meta d-flex gap-3 text-muted small mb-4"><span>{{ item.author }}</span><span>{{ item.published_date|date:'F d, Y' }}</span><span>{{ item.views }} views</span></div><img src="{{ item.image }}" alt="{{ item.title }}" class="img-fluid rounded mb-4"><div class="article-content">{{ item.content|linebreaksbr }}</div></article></section>{% endblock %}
''',
    "templates/video_list.html": '''{% extends 'base.html' %}{% block title %}Videos{% endblock %}{% block content %}<section class="page-banner"><div class="container"><h1>Videos</h1></div></section><section class="container py-5"><div class="row g-4">{% for item in items %}<div class="col-md-6 col-xl-4"><article class="news-card h-100"><img src="{{ item.thumbnail }}" alt="{{ item.title }}"><div class="news-body"><span class="badge bg-primary">{{ item.category.name }}</span><h5>{{ item.title }}</h5><p>{{ item.description }}</p><div class="small text-muted d-flex justify-content-between"><span>{{ item.published_date|date:'M d, Y' }}</span><span>{{ item.views }} views</span></div><a href="{% url 'video_detail' item.slug %}" class="btn btn-outline-primary mt-3">Watch Video</a></div></article></div>{% endfor %}</div></section>{% endblock %}
''',
    "templates/video_detail.html": '''{% extends 'base.html' %}{% block title %}{{ item.title }}{% endblock %}{% block content %}<section class="container py-5"><article class="article-box"><h1>{{ item.title }}</h1><div class="video-frame mb-4"><iframe src="https://www.youtube.com/embed/ysz5S6PUM-U" title="{{ item.title }}" allowfullscreen></iframe></div><p>{{ item.description }}</p></article></section>{% endblock %}
''',
    "templates/search_results.html": '''{% extends 'base.html' %}{% block title %}Search Results{% endblock %}{% block content %}<section class="page-banner"><div class="container"><h1>Search Results</h1><p class="mb-0">Showing results for: <strong>{{ query }}</strong></p></div></section><section class="container py-5">{% if query %}{% for section, items in results %}{% if items %}<div class="mb-5"><h3>{{ section }}</h3><ul class="list-group list-group-flush">{% for item in items %}<li class="list-group-item">{% if section == 'News' %}<a href="{% url 'news_detail' item.slug %}">{{ item.title }}</a>{% elif section == 'Analysis' %}<a href="{% url 'analysis_detail' item.slug %}">{{ item.title }}</a>{% elif section == 'Companies' %}<a href="{% url 'company_detail' item.symbol %}">{{ item.name }}</a>{% elif section == 'IPO' %}<a href="{% url 'ipo_detail' item.slug %}">{{ item.issue_name }}</a>{% elif section == 'Education' %}<a href="{% url 'education_detail' item.slug %}">{{ item.title }}</a>{% elif section == 'Videos' %}<a href="{% url 'video_detail' item.slug %}">{{ item.title }}</a>{% else %}{{ item.company.name }} - {{ item.fiscal_year }}{% endif %}</li>{% endfor %}</ul></div>{% endif %}{% endfor %}{% else %}<div class="empty-state">Enter a keyword to search the site.</div>{% endif %}</section>{% endblock %}
''',
    "templates/register.html": '''{% extends 'base.html' %}{% block title %}Register{% endblock %}{% block content %}<section class="container py-5"><div class="row justify-content-center"><div class="col-lg-5"><div class="card p-4 shadow-sm"><h3>Create an Account</h3><form method="post">{% csrf_token %}{{ form.as_p }}<button type="submit" class="btn btn-success w-100">Register</button></form></div></div></div></section>{% endblock %}
''',
    "templates/login.html": '''{% extends 'base.html' %}{% block title %}Login{% endblock %}{% block content %}<section class="container py-5"><div class="row justify-content-center"><div class="col-lg-5"><div class="card p-4 shadow-sm"><h3>Login</h3><form method="post">{% csrf_token %}{{ form.as_p }}<div class="d-flex justify-content-between align-items-center mb-3"><label><input type="checkbox" name="remember_me"> Remember Me</label><a href="#">Forgot Password</a></div><button type="submit" class="btn btn-success w-100">Login</button></form></div></div></div></section>{% endblock %}
''',
    "templates/profile.html": '''{% extends 'base.html' %}{% block title %}Profile{% endblock %}{% block content %}<section class="container py-5"><div class="card p-4"><h2>Profile</h2><ul class="list-group list-group-flush"><li class="list-group-item"><strong>Username:</strong> {{ user.username }}</li><li class="list-group-item"><strong>Email:</strong> {{ user.email }}</li><li class="list-group-item"><strong>Date Joined:</strong> {{ user.date_joined|date:'F d, Y' }}</li></ul></div></section>{% endblock %}
''',
    "templates/bookmarks.html": '''{% extends 'base.html' %}{% block title %}Saved Articles{% endblock %}{% block content %}<section class="container py-5"><h2>Saved Articles</h2><div class="row g-3">{% for item in items %}<div class="col-md-6"><div class="card p-3"><a href="{{ item.content_object.get_absolute_url }}">{{ item.content_object.title }}</a></div></div>{% empty %}<div class="col-12"><div class="empty-state">No saved articles yet.</div></div>{% endfor %}</div></section>{% endblock %}
''',
    "templates/contact.html": '''{% extends 'base.html' %}{% block title %}Contact{% endblock %}{% block content %}<section class="container py-5"><div class="row justify-content-center"><div class="col-lg-7"><div class="card p-4"><h2>Contact Us</h2><form method="post">{% csrf_token %}{{ form.as_p }}<button type="submit" class="btn btn-success">Submit Message</button></form></div></div></div></section>{% endblock %}
''',
    "templates/about.html": '''{% extends 'base.html' %}{% block title %}About Share Market Analysis Hub{% endblock %}{% block content %}<section class="container py-5"><article class="article-box"><h1>About Share Market Analysis Hub</h1><p>Share Market Analysis Hub is designed to keep investors, learners, and wall street enthusiasts informed with timely updates, analysis, and educational content.</p><h3>Mission</h3><p>To deliver clear, timely market information and smart education for better investment decisions.</p><h3>Features</h3><ul><li>Market news and roundups</li><li>Sector and company insights</li><li>IPO and dividend monitoring</li><li>Educational market content</li></ul></article></section>{% endblock %}
''',
    "templates/404.html": '{% extends "base.html" %}{% block content %}<section class="container py-5 text-center"><h1>404</h1><p>The page you are looking for does not exist.</p><a href="{% url "home" %}" class="btn btn-success">Back to Home</a></section>{% endblock %}',
    "templates/403.html": '{% extends "base.html" %}{% block content %}<section class="container py-5 text-center"><h1>403</h1><p>You do not have permission to access this page.</p></section>{% endblock %}',
    "templates/500.html": '{% extends "base.html" %}{% block content %}<section class="container py-5 text-center"><h1>500</h1><p>Something went wrong on our end.</p></section>{% endblock %}',
    "static/css/style.css": '''body{font-family:'Inter',sans-serif;background:#f3f6f1;color:#1d2621}a{text-decoration:none}.bg-green{background:#0f5c3c!important}.top-header{background:#0b3d2a}.brand-mark{display:grid;place-items:center;width:28px;height:28px;border-radius:8px;background:#1f8f5b;color:#fff}.search-box{max-width:200px}.navbar-nav{align-items:center}.ticker-bar{background:#eef5ef;border-top:1px solid #dfe9e2;border-bottom:1px solid #dfe9e2}.ticker-wrap{display:flex;flex-wrap:wrap;gap:16px;align-items:center;padding:8px 0;font-size:.86rem}.ticker-label{font-weight:800;color:#0f5c3c}.hero-section{background:linear-gradient(120deg,rgba(15,92,60,.9),rgba(31,143,91,.6)),url('https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?auto=format&fit=crop&w=1400&q=80');background-size:cover;padding:120px 0;color:#fff}.hero-copy h1{font-size:clamp(2.4rem,4vw,4rem);font-weight:800}.hero-copy h2{font-size:clamp(1.2rem,2vw,2.1rem);font-weight:600;margin-bottom:1rem}.eyebrow{display:inline-block;padding:.4rem .85rem;border-radius:999px;background:rgba(255,255,255,.12);font-size:.8rem;text-transform:uppercase;letter-spacing:.08em;margin-bottom:1rem}.hero-visual{position:relative;min-height:300px}.mini-card{position:absolute;background:rgba(255,255,255,.94);color:#133a30;border-radius:18px;padding:20px;box-shadow:0 20px 40px rgba(0,0,0,.12)}.top-card{top:25px;right:10px}.bottom-card{left:0;bottom:20px}.mini-card span{display:block;font-size:.8rem;color:#597065}.mini-card strong{display:block;font-size:1.8rem;margin:8px 0}.section-head{border-bottom:1px solid #dfe7df;padding-bottom:10px}.section-head h3{margin:0;font-weight:700}.market-card,.news-card,.company-card,.article-box,.card,.company-profile,.featured-card,.mini-story{background:#fff;border:1px solid #e7ece6;border-radius:16px;box-shadow:0 10px 18px rgba(10,25,18,.04)}.market-card{padding:20px;height:100%}.market-card span{font-size:.8rem;color:#5d7468}.market-card h4{margin-top:10px;font-weight:800}.chart-shell{background:#fff;border-radius:16px;border:1px solid #e7ece6;padding:16px;height:360px}.breaking-news-bar{background:#fff4ee;border-top:1px solid #f5d1c9;border-bottom:1px solid #f5d1c9}.breaking-badge{background:#d63b2e;color:#fff;padding:8px 12px;border-radius:999px;font-weight:700}.breaking-text{display:flex;gap:18px;white-space:nowrap;overflow:hidden}.featured-card{overflow:hidden}.featured-card img{width:100%;height:400px;object-fit:cover}.featured-body{padding:24px}.badge-green{background:#eaf7ef;color:#0f5c3c}.news-card img{width:100%;height:220px;object-fit:cover;border-radius:16px 16px 0 0}.news-body{padding:18px}.news-card h5{margin:14px 0 10px;font-weight:700}.meta-row{margin-top:10px}.mini-story{display:flex;align-items:center;gap:15px;padding:12px}.mini-story img{width:120px;height:90px;object-fit:cover;border-radius:12px}.mini-story h5{font-size:1rem;margin:8px 0}.company-logo,.company-detail-logo{width:52px;height:52px;border-radius:14px;object-fit:cover}.company-card{padding:20px}.company-metrics{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:14px}.company-metrics span{display:block;font-size:.8rem;color:#5f7269}.company-metrics strong{display:block;font-size:1.05rem}.view-all{color:#0f5c3c;font-weight:650}.trending-list{padding-left:1.25rem;margin:0}.trending-list li{padding:12px 8px;border-bottom:1px solid #e7ece6}.newsletter-section{background:#edf7ee}.newsletter-box{background:#fff;border:1px solid #dfeee5;border-radius:20px;padding:30px}.site-footer{background:#0d3829;color:#e8f3ed}.footer-links a{color:#dbe9e1}.social-icons a{display:inline-flex;width:36px;height:36px;align-items:center;justify-content:center;border-radius:50%;background:rgba(255,255,255,.08);margin-right:8px;color:#fff}.footer-bottom{background:rgba(0,0,0,.12)}.disclaimer-bar{background:#f8f3e6;color:#5d5132}.back-to-top{position:fixed;right:22px;bottom:22px;display:none;border-radius:50%;width:48px;height:48px}.page-banner{background:linear-gradient(120deg,#0e533c,#1f8f5b);color:#fff;padding:70px 0 40px}.page-banner h1{margin:0}.article-box{padding:28px}.article-content{font-size:1.04rem;line-height:1.8}.comment-item{background:#f7faf8;border:1px solid #e5ece7;border-radius:12px;padding:14px 16px;margin-bottom:12px}.sidebar-box{background:#fff;border:1px solid #e7ece6;border-radius:16px;padding:20px;margin-bottom:18px}.sidebar-list{list-style:none;padding:0;margin:0}.sidebar-list li{padding:10px 0;border-bottom:1px solid #edf1ee}.snapshot-list div{display:flex;justify-content:space-between;padding:8px 0;border-bottom:1px solid #edf1ee}.ad-box{display:grid;place-items:center;min-height:170px;background:linear-gradient(135deg,#edf7ee,#f9fafb);color:#64766a;font-weight:700}.video-frame{position:relative;padding-top:56.25%}.video-frame iframe{position:absolute;inset:0;width:100%;height:100%;border:0;border-radius:14px}.empty-state{background:#fff;border:1px dashed #ccdbd0;border-radius:16px;padding:25px;text-align:center;color:#567069}.btn-primary{background:#1f8f5b;border-color:#1f8f5b}.btn-primary:hover{background:#167148;border-color:#167148}.btn-success{background:#1f8f5b;border-color:#1f8f5b}.btn-outline-success:hover{background:#1f8f5b;border-color:#1f8f5b}.form-control{border-radius:10px}.@media (max-width:991px){.hero-section{padding:80px 0}.top-header .container{flex-direction:column;align-items:flex-start}}@media (max-width:576px){.hero-copy h1{font-size:2.4rem}.featured-card img{height:280px}.search-box{max-width:120px}.news-body,.featured-body,.article-box{padding:18px}}
''',
    "static/js/main.js": '''document.addEventListener('DOMContentLoaded', function () {
  const backToTop = document.getElementById('backToTop');
  if (backToTop) {
    window.addEventListener('scroll', function () {
      backToTop.style.display = window.scrollY > 300 ? 'block' : 'none';
    });
    backToTop.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });
  }
});
''',
}

for relative_path, text in files.items():
    p = base / relative_path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding='utf-8')

print('Portal setup complete.')
