from django.contrib import admin
from .models import Category, CustomerProfile, Food, Invoice, Notification, Order, OrderItem, Payment, Review


@admin.register(Food)
class FoodAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "availability", "featured")
    list_filter = ("category", "availability", "featured")
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "customer", "total", "payment_status", "status", "created_at")
    list_filter = ("status", "payment_status", "payment_method")
    search_fields = ("order_number", "customer_name", "phone")


admin.site.register([Category, CustomerProfile, OrderItem, Payment, Invoice, Notification, Review])

