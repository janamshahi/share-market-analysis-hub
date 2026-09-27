from datetime import timedelta

from django.contrib import admin
from django.contrib import messages
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group, User
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils import timezone

from .models import (
    Analysis,
    Bookmark,
    Category,
    Comment,
    Company,
    ContactMessage,
    Dividend,
    EducationalArticle,
    IPO,
    MarketEvent,
    MarketHistory,
    MarketSummary,
    News,
    NewsletterSubscriber,
    Video,
)
from .services.nepse import NepseFeedError, refresh_market_data


class MarketAdminSite(admin.AdminSite):
    site_header = 'Share Market Analysis Hub'
    site_title = 'Market Hub Administration'
    index_title = 'Content and market operations'
    index_template = 'admin/dashboard_index.html'
    login_template = 'admin/market_login.html'

    def get_urls(self):
        custom_urls = [
            path(
                'refresh-market/',
                self.admin_view(self.refresh_market_view),
                name='refresh-market',
            ),
        ]
        return custom_urls + super().get_urls()

    def refresh_market_view(self, request):
        if request.method != 'POST':
            return redirect('admin:index')
        try:
            summary = refresh_market_data()
        except NepseFeedError as exc:
            messages.error(request, f'NEPSE data refresh failed: {exc}')
        else:
            messages.success(
                request,
                f'NEPSE market data updated to {summary.nepse_index} at '
                f'{summary.date:%Y-%m-%d %H:%M:%S %Z}.',
            )
        return redirect('admin:index')

    def index(self, request, extra_context=None):
        extra_context = extra_context or {}
        latest_market = MarketSummary.objects.filter(
            source='Nepal Stock Exchange API',
            date__gte=timezone.now() - timedelta(hours=24),
        ).order_by('-date').first()
        latest_articles = News.objects.order_by('-published_date')[:5]
        unread_messages = ContactMessage.objects.filter(is_read=False).count()
        pending_comments = Comment.objects.filter(approved=False).count()
        pending_news = News.objects.filter(is_published=True, is_verified=False).count()
        chart_history = MarketHistory.objects.exclude(
            source__iexact='Demo data',
        )
        latest_chart_point = chart_history.order_by('-date').first()
        extra_context.update({
            'dashboard_cards': [
                {
                    'label': 'Verified news',
                    'count': News.objects.filter(is_published=True, is_verified=True).count(),
                    'url': reverse('admin:news_news_changelist'),
                    'icon': 'bi-newspaper',
                },
                {
                    'label': 'News awaiting verification',
                    'count': pending_news,
                    'url': reverse('admin:news_news_changelist') + '?is_verified__exact=0',
                    'icon': 'bi-patch-exclamation',
                    'attention': pending_news > 0,
                },
                {
                    'label': 'Market analysis',
                    'count': Analysis.objects.filter(is_published=True, is_verified=True).count(),
                    'url': reverse('admin:news_analysis_changelist'),
                    'icon': 'bi-graph-up-arrow',
                },
                {
                    'label': 'NEPSE chart points',
                    'count': chart_history.count(),
                    'url': reverse('admin:news_markethistory_changelist'),
                    'icon': 'bi-bar-chart-line',
                },
                {
                    'label': 'Companies',
                    'count': Company.objects.filter(
                        is_verified=True,
                        data_as_of__gte=timezone.now() - timedelta(hours=24),
                    ).count(),
                    'url': reverse('admin:news_company_changelist'),
                    'icon': 'bi-buildings',
                },
                {
                    'label': 'Active members',
                    'count': User.objects.filter(is_active=True).count(),
                    'url': reverse('admin:auth_user_changelist'),
                    'icon': 'bi-people',
                },
                {
                    'label': 'IPO listings',
                    'count': IPO.objects.filter(is_verified=True).count(),
                    'url': reverse('admin:news_ipo_changelist'),
                    'icon': 'bi-bank',
                },
                {
                    'label': 'Dividend notices',
                    'count': Dividend.objects.filter(is_verified=True).count(),
                    'url': reverse('admin:news_dividend_changelist'),
                    'icon': 'bi-cash-coin',
                },
                {
                    'label': 'Education articles',
                    'count': EducationalArticle.objects.filter(is_published=True, is_verified=True).count(),
                    'url': reverse('admin:news_educationalarticle_changelist'),
                    'icon': 'bi-book',
                },
                {
                    'label': 'Market videos',
                    'count': Video.objects.filter(is_published=True, is_verified=True).count(),
                    'url': reverse('admin:news_video_changelist'),
                    'icon': 'bi-play-btn',
                },
                {
                    'label': 'Upcoming events',
                    'count': MarketEvent.objects.filter(
                        is_verified=True,
                        date__gte=timezone.localdate(),
                    ).count(),
                    'url': reverse('admin:news_marketevent_changelist'),
                    'icon': 'bi-calendar-event',
                },
                {
                    'label': 'Active subscribers',
                    'count': NewsletterSubscriber.objects.filter(is_active=True).count(),
                    'url': reverse('admin:news_newslettersubscriber_changelist'),
                    'icon': 'bi-envelope-check',
                },
                {
                    'label': 'Unread messages',
                    'count': unread_messages,
                    'url': reverse('admin:news_contactmessage_changelist'),
                    'icon': 'bi-inbox',
                    'attention': unread_messages > 0,
                },
                {
                    'label': 'Comments to review',
                    'count': pending_comments,
                    'url': reverse('admin:news_comment_changelist'),
                    'icon': 'bi-chat-left-text',
                    'attention': pending_comments > 0,
                },
            ],
            'latest_market': latest_market,
            'latest_chart_point': latest_chart_point,
            'chart_history_count': chart_history.count(),
            'market_refresh_url': reverse('admin:refresh-market'),
            'chart_history_url': reverse('admin:news_markethistory_changelist'),
            'chart_provider_url': 'https://www.merolagani.com/indices.aspx',
            'latest_articles': latest_articles,
            'unread_messages': unread_messages,
            'pending_comments': pending_comments,
            'quick_actions': [
                {
                    'label': 'Write a news story',
                    'url': reverse('admin:news_news_add'),
                    'icon': 'bi-pencil-square',
                },
                {
                    'label': 'Add market analysis',
                    'url': reverse('admin:news_analysis_add'),
                    'icon': 'bi-graph-up',
                },
                {
                    'label': 'Manage members',
                    'url': reverse('admin:auth_user_changelist'),
                    'icon': 'bi-person-gear',
                },
                {
                    'label': 'Review inbox',
                    'url': reverse('admin:news_contactmessage_changelist'),
                    'icon': 'bi-envelope-open',
                },
                {
                    'label': 'Add a company',
                    'url': reverse('admin:news_company_add'),
                    'icon': 'bi-building-add',
                },
                {
                    'label': 'Add an IPO notice',
                    'url': reverse('admin:news_ipo_add'),
                    'icon': 'bi-bank',
                },
                {
                    'label': 'Add a dividend notice',
                    'url': reverse('admin:news_dividend_add'),
                    'icon': 'bi-cash-coin',
                },
                {
                    'label': 'Add education article',
                    'url': reverse('admin:news_educationalarticle_add'),
                    'icon': 'bi-book',
                },
                {
                    'label': 'Add a market video',
                    'url': reverse('admin:news_video_add'),
                    'icon': 'bi-play-btn',
                },
                {
                    'label': 'Add a market event',
                    'url': reverse('admin:news_marketevent_add'),
                    'icon': 'bi-calendar-plus',
                },
                {
                    'label': 'Manage categories',
                    'url': reverse('admin:news_category_changelist'),
                    'icon': 'bi-tags',
                },
            ],
        })
        context = {
            **extra_context,
            'title': self.index_title,
            'site_header': self.site_header,
            'site_title': self.site_title,
        }
        return TemplateResponse(
            request,
            self.index_template,
            context,
        )


admin_site = MarketAdminSite(name='admin')
admin_site.register(User, UserAdmin)
admin_site.register(Group, GroupAdmin)


@admin.register(Category, site=admin_site)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'category_type', 'slug')
    list_filter = ('category_type',)
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}


class VerifiedContentAdmin(admin.ModelAdmin):
    verification_help_text = (
        'Check this only after adding the original source URL. Verified records '
        'are eligible to appear on the public website.'
    )

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        formfield = super().formfield_for_dbfield(db_field, request, **kwargs)
        if formfield and db_field.name == 'source_url':
            formfield.help_text = 'Required before this record can be verified and shown publicly.'
        elif formfield and db_field.name == 'is_verified':
            formfield.help_text = self.verification_help_text
        elif formfield and db_field.name == 'is_published':
            formfield.help_text = 'Must be enabled, along with verification, for articles to appear publicly.'
        return formfield

    def save_model(self, request, obj, form, change):
        obj.full_clean()
        super().save_model(request, obj, form, change)


class ArticleAdmin(VerifiedContentAdmin):
    list_display = ('title', 'analysis_type', 'category', 'author', 'published_date', 'is_published', 'is_verified', 'views')
    list_filter = ('is_published', 'is_verified', 'analysis_type', 'category', 'published_date')
    search_fields = ('title', 'summary', 'content', 'author', 'source_url')
    date_hierarchy = 'published_date'
    prepopulated_fields = {'slug': ('title',)}
    list_editable = ('is_published',)
    list_per_page = 25
    fields = (
        'title', 'slug', 'analysis_type', 'category', 'image', 'summary', 'content',
        'author', 'published_date', 'is_featured', 'is_published', 'is_verified',
        'source_url', 'views', 'tags',
    )


admin_site.register(Analysis, ArticleAdmin)


class EducationalArticleAdmin(VerifiedContentAdmin):
    list_display = ('title', 'category', 'author', 'published_date', 'is_published', 'is_verified', 'views')
    list_filter = ('is_published', 'is_verified', 'category', 'published_date')
    search_fields = ('title', 'summary', 'content', 'author', 'source_url')
    date_hierarchy = 'published_date'
    prepopulated_fields = {'slug': ('title',)}
    list_editable = ('is_published',)
    list_per_page = 25


admin_site.register(EducationalArticle, EducationalArticleAdmin)


@admin.register(News, site=admin_site)
class NewsAdmin(VerifiedContentAdmin):
    list_display = ('title', 'category', 'author', 'published_date', 'is_featured', 'is_published', 'is_verified', 'views')
    list_filter = ('is_published', 'is_verified', 'is_featured', 'is_breaking', 'category', 'published_date')
    search_fields = ('title', 'summary', 'content', 'author', 'source_url')
    date_hierarchy = 'published_date'
    prepopulated_fields = {'slug': ('title',)}
    list_editable = ('is_featured', 'is_published')
    list_per_page = 25


@admin.register(Video, site=admin_site)
class VideoAdmin(VerifiedContentAdmin):
    list_display = ('title', 'category', 'published_date', 'is_published', 'is_verified', 'views')
    list_filter = ('is_published', 'is_verified', 'category', 'published_date')
    search_fields = ('title', 'description')
    date_hierarchy = 'published_date'
    prepopulated_fields = {'slug': ('title',)}


@admin.register(Company, site=admin_site)
class CompanyAdmin(VerifiedContentAdmin):
    list_display = ('symbol', 'name', 'sector', 'current_price', 'data_as_of', 'percentage_change', 'is_verified', 'is_featured')
    list_filter = ('sector', 'is_featured', 'is_verified')
    search_fields = ('symbol', 'name', 'sector', 'source_url')
    list_editable = ('is_featured',)
    ordering = ('symbol',)
    list_per_page = 50

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        formfield = super().formfield_for_dbfield(db_field, request, **kwargs)
        if formfield and db_field.name == 'data_as_of':
            formfield.help_text = 'Required and must be within the last 24 hours before company data can be verified.'
        return formfield


@admin.register(MarketSummary, site=admin_site)
class MarketSummaryAdmin(admin.ModelAdmin):
    list_display = ('date', 'nepse_index', 'nepse_change', 'turnover', 'transactions', 'source')
    list_filter = ('source', 'date')
    date_hierarchy = 'date'
    ordering = ('-date',)
    list_per_page = 50


@admin.register(MarketHistory, site=admin_site)
class MarketHistoryAdmin(admin.ModelAdmin):
    list_display = ('date', 'nepse_value', 'nepse_change', 'nepse_percentage', 'turnover', 'volume', 'transactions', 'source')
    list_filter = ('source', 'date')
    search_fields = ('source',)
    ordering = ('-date',)
    list_per_page = 100
    readonly_fields = ('created_at',)


@admin.register(IPO, site=admin_site)
class IPOAdmin(VerifiedContentAdmin):
    list_display = ('issue_name', 'company', 'status', 'opening_date', 'closing_date', 'price_per_share', 'is_verified')
    list_filter = ('status', 'is_verified', 'opening_date', 'closing_date')
    search_fields = ('issue_name', 'company', 'source_url')
    date_hierarchy = 'opening_date'
    prepopulated_fields = {'slug': ('issue_name',)}


@admin.register(Dividend, site=admin_site)
class DividendAdmin(VerifiedContentAdmin):
    list_display = ('company', 'fiscal_year', 'cash_dividend', 'bonus_share', 'announcement_date', 'status', 'is_verified')
    list_filter = ('status', 'fiscal_year', 'is_verified', 'announcement_date')
    search_fields = ('company__name', 'company__symbol', 'fiscal_year', 'source_url')
    date_hierarchy = 'announcement_date'


@admin.register(MarketEvent, site=admin_site)
class MarketEventAdmin(VerifiedContentAdmin):
    list_display = ('title', 'event_type', 'date', 'is_verified')
    list_filter = ('event_type', 'is_verified', 'date')
    search_fields = ('title', 'description', 'source_url')
    date_hierarchy = 'date'


@admin.register(Comment, site=admin_site)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('user', 'content_type', 'created_at', 'approved')
    list_filter = ('approved', 'created_at', 'content_type')
    search_fields = ('user__username', 'comment')
    list_editable = ('approved',)
    readonly_fields = ('user', 'content_type', 'object_id', 'created_at')


@admin.register(Bookmark, site=admin_site)
class BookmarkAdmin(admin.ModelAdmin):
    list_display = ('user', 'content_type', 'object_id', 'created_at')
    list_filter = ('content_type', 'created_at')
    search_fields = ('user__username',)
    readonly_fields = ('user', 'content_type', 'object_id', 'created_at')


@admin.register(NewsletterSubscriber, site=admin_site)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ('email', 'subscribed_at', 'is_active')
    list_filter = ('is_active', 'subscribed_at')
    search_fields = ('email',)
    list_editable = ('is_active',)
    date_hierarchy = 'subscribed_at'


@admin.register(ContactMessage, site=admin_site)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'name', 'email', 'created_at', 'is_read')
    list_filter = ('is_read', 'created_at')
    search_fields = ('name', 'email', 'subject', 'message')
    list_editable = ('is_read',)
    date_hierarchy = 'created_at'
    readonly_fields = ('name', 'email', 'subject', 'message', 'created_at')
