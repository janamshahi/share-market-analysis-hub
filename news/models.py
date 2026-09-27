from django.contrib.auth.models import User
from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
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


class VerifiedRecord(models.Model):
    source_url = models.URLField(max_length=500, blank=True)
    is_verified = models.BooleanField(default=False)

    class Meta:
        abstract = True

    def clean(self):
        super().clean()
        if self.is_verified and not self.source_url:
            raise ValidationError({
                'source_url': 'A source URL is required before this record can be verified.'
            })


class BaseArticle(VerifiedRecord):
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
    ANALYSIS_TYPES = [
        ('general', 'General'),
        ('technical', 'Technical'),
        ('fundamental', 'Fundamental'),
    ]
    analysis_type = models.CharField(
        max_length=20,
        choices=ANALYSIS_TYPES,
        default='general',
    )
    comments = GenericRelation('Comment', related_query_name='analysis_comment')
    bookmarks = GenericRelation('Bookmark', related_query_name='analysis_bookmark')

    def get_absolute_url(self):
        return reverse('analysis_detail', args=[str(self.slug)])


class EducationalArticle(BaseArticle):
    comments = GenericRelation('Comment', related_query_name='education_comment')
    bookmarks = GenericRelation('Bookmark', related_query_name='education_bookmark')

    def get_absolute_url(self):
        return reverse('education_detail', args=[str(self.slug)])


class Video(VerifiedRecord):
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


class Company(VerifiedRecord):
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
    data_as_of = models.DateTimeField(null=True, blank=True)

    def clean(self):
        super().clean()
        if self.is_verified and not self.data_as_of:
            raise ValidationError({
                'data_as_of': 'Add the market-data timestamp before verifying company figures.'
            })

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
    source = models.CharField(max_length=80, default='Manual')

    def __str__(self):
        return f'{self.nepse_index} / {self.date}'


class MarketHistory(models.Model):
    date = models.DateTimeField(default=timezone.now)
    nepse_value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    nepse_change = models.DecimalField(max_digits=12, decimal_places=2, blank=True, null=True, default=None)
    nepse_percentage = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True, default=None)
    turnover = models.DecimalField(max_digits=18, decimal_places=2, blank=True, null=True, default=None)
    volume = models.PositiveIntegerField(blank=True, null=True, default=None)
    transactions = models.PositiveIntegerField(blank=True, null=True, default=None)
    source = models.CharField(max_length=80, default='Manual')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['date']

    def __str__(self):
        return f'{self.date}: {self.nepse_value}'


class IPO(VerifiedRecord):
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


class Dividend(VerifiedRecord):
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


class MarketEvent(VerifiedRecord):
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
