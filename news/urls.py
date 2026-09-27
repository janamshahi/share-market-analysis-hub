from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('api/nepse-chart/', views.nepse_chart_data, name='nepse_chart_data'),
    path('api/market/nepse/', views.nepse_chart_data, name='market_nepse_api'),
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
    path('logout/', auth_views.LogoutView.as_view(next_page='home'), name='logout'),
    path(
        'password-reset/',
        auth_views.PasswordResetView.as_view(
            template_name='registration/password_reset_form.html',
            email_template_name='registration/password_reset_email.html',
            subject_template_name='registration/password_reset_subject.txt',
        ),
        name='password_reset',
    ),
    path(
        'password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='registration/password_reset_done.html',
        ),
        name='password_reset_done',
    ),
    path(
        'password-reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='registration/password_reset_confirm.html',
        ),
        name='password_reset_confirm',
    ),
    path(
        'password-reset/complete/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='registration/password_reset_complete.html',
        ),
        name='password_reset_complete',
    ),
    path('accounts/login/', views.legacy_login_redirect, name='legacy_login'),
    path('profile/', views.profile, name='profile'),
    path('bookmarks/', views.bookmarks, name='bookmarks'),
    path('bookmark/<str:model>/<slug:slug>/', views.toggle_bookmark, name='toggle_bookmark'),
    path('contact/', views.contact_view, name='contact'),
    path('about/', views.about, name='about'),
    path('newsletter/', views.newsletter_submit, name='newsletter_submit'),
]
