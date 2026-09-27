from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("menu/", views.menu, name="menu"),
    path("menu/<slug:slug>/", views.food_detail, name="food_detail"),
    path("register/", views.register, name="register"),
    path("login/", views.customer_login, name="login"),
    path("logout/", views.customer_logout, name="logout"),
    path("cart/", views.cart_view, name="cart"),
    path("cart/add/<int:food_id>/", views.add_to_cart, name="add_to_cart"),
    path("cart/update/", views.update_cart, name="update_cart"),
    path("cart/clear/", views.clear_cart, name="clear_cart"),
    path("checkout/", views.checkout, name="checkout"),
    path("orders/", views.order_list, name="order_list"),
    path("orders/<str:order_number>/", views.order_detail, name="order_detail"),
    path("orders/<str:order_number>/invoice/", views.invoice_pdf, name="invoice_pdf"),
    path("notifications/", views.notifications, name="notifications"),
    path("notifications/read/", views.mark_notifications_read, name="mark_notifications_read"),
    path("profile/", views.profile, name="profile"),
    path("menu/<slug:slug>/review/", views.add_review, name="add_review"),
    path("adminresturent/", views.restaurant_login, name="restaurant_login"),
    path("adminresturent/dashboard/", views.restaurant_dashboard, name="restaurant_dashboard"),
    path("adminresturent/orders/<str:order_number>/status/", views.admin_order_status, name="admin_order_status"),
]
