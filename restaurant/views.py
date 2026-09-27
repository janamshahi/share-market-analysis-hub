import uuid
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from .forms import RegistrationForm, ReviewForm
from .models import Category, CustomerProfile, Food, Invoice, Notification, Order, OrderItem, Payment, Review

DELIVERY_CHARGE = Decimal("50.00")


def cart_data(request):
    raw = request.session.get("cart", {})
    items, subtotal = [], Decimal("0")
    for food_id, quantity in raw.items():
        food = Food.objects.filter(pk=food_id, availability=True).select_related("category").first()
        if food:
            quantity = max(1, int(quantity))
            line = food.price * quantity
            items.append({"food": food, "quantity": quantity, "subtotal": line})
            subtotal += line
    return items, subtotal


def home(request):
    return render(request, "restaurant/home.html", {"foods": Food.objects.filter(availability=True, featured=True)[:6], "categories": Category.objects.filter(is_active=True), "reviews": Review.objects.filter(approved=True).select_related("customer", "food")[:6]})


def menu(request):
    foods = Food.objects.filter(availability=True).select_related("category")
    query, category, sort = request.GET.get("q", "").strip(), request.GET.get("category", ""), request.GET.get("sort", "")
    if query:
        foods = foods.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if category:
        foods = foods.filter(category__slug=category)
    if sort in ("price", "-price"):
        foods = foods.order_by(sort)
    return render(request, "restaurant/menu.html", {"foods": foods, "categories": Category.objects.filter(is_active=True), "query": query, "selected_category": category})


def food_detail(request, slug):
    food = get_object_or_404(Food, slug=slug, availability=True)
    return render(request, "restaurant/food_detail.html", {"food": food, "reviews": food.reviews.filter(approved=True).select_related("customer")})


def register(request):
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Welcome to Hungry Restaurant!")
        return redirect("home")
    return render(request, "restaurant/form.html", {"form": form, "title": "Create your account"})


def customer_login(request):
    if request.method == "POST":
        user = authenticate(request, username=request.POST.get("username"), password=request.POST.get("password"))
        if user:
            login(request, user)
            return redirect(request.GET.get("next") or "home")
        messages.error(request, "Invalid username or password.")
    return render(request, "restaurant/login.html")


def customer_logout(request):
    logout(request)
    return redirect("home")


def add_to_cart(request, food_id):
    if request.method != "POST":
        return redirect("menu")
    food = get_object_or_404(Food, pk=food_id, availability=True)
    cart = request.session.get("cart", {})
    key = str(food.pk)
    cart[key] = int(cart.get(key, 0)) + max(1, int(request.POST.get("quantity", 1)))
    request.session["cart"] = cart
    messages.success(request, f"{food.name} added to your cart.")
    return redirect(request.POST.get("next") or "cart")


def cart_view(request):
    items, subtotal = cart_data(request)
    return render(request, "restaurant/cart.html", {"items": items, "subtotal": subtotal, "delivery": DELIVERY_CHARGE, "total": subtotal + DELIVERY_CHARGE if items else Decimal("0")})


def update_cart(request):
    cart = request.session.get("cart", {})
    for key, value in request.POST.items():
        if key.startswith("quantity_"):
            food_id = key.removeprefix("quantity_")
            try:
                quantity = int(value)
                if quantity > 0:
                    cart[food_id] = quantity
                else:
                    cart.pop(food_id, None)
            except ValueError:
                continue
    request.session["cart"] = cart
    return redirect("cart")


def clear_cart(request):
    if request.method == "POST":
        request.session["cart"] = {}
    return redirect("cart")


@login_required
def checkout(request):
    items, subtotal = cart_data(request)
    if not items:
        messages.error(request, "Your cart is empty.")
        return redirect("menu")
    profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        name, phone, address = request.POST.get("customer_name", "").strip(), request.POST.get("phone", "").strip(), request.POST.get("address", "").strip()
        if not name or not phone or not address:
            messages.error(request, "Name, phone, and delivery address are required.")
        else:
            with transaction.atomic():
                order = Order.objects.create(customer=request.user, order_number=f"ORD-{uuid.uuid4().hex[:8].upper()}", customer_name=name, phone=phone, delivery_address=address, notes=request.POST.get("notes", ""), payment_method=request.POST.get("payment_method", "cod"), subtotal=subtotal, total=subtotal + DELIVERY_CHARGE)
                for item in items:
                    OrderItem.objects.create(order=order, food=item["food"], quantity=item["quantity"], price=item["food"].price)
                Payment.objects.create(order=order, amount=order.total, status="pending")
                Invoice.objects.create(order=order, invoice_number=f"INV-{order.pk:06d}")
                Notification.objects.create(customer=request.user, title="Order placed", message=f"Your order {order.order_number} has been placed successfully.")
            request.session["cart"] = {}
            return redirect("order_detail", order_number=order.order_number)
    return render(request, "restaurant/checkout.html", {"items": items, "subtotal": subtotal, "delivery": DELIVERY_CHARGE, "total": subtotal + DELIVERY_CHARGE, "profile": profile})


@login_required
def order_list(request):
    return render(request, "restaurant/orders.html", {"orders": request.user.food_orders.all()})


@login_required
def order_detail(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related("items__food"), order_number=order_number, customer=request.user)
    return render(request, "restaurant/order_detail.html", {"order": order})


@login_required
def notifications(request):
    return render(request, "restaurant/notifications.html", {"notifications": request.user.food_notifications.all()})


@login_required
def mark_notifications_read(request):
    if request.method == "POST":
        request.user.food_notifications.filter(is_read=False).update(is_read=True)
    return redirect("notifications")


@login_required
def profile(request):
    profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        request.user.first_name = request.POST.get("first_name", "")
        request.user.last_name = request.POST.get("last_name", "")
        request.user.email = request.POST.get("email", "")
        profile.phone = request.POST.get("phone", "")
        profile.address = request.POST.get("address", "")
        request.user.save()
        profile.save()
        messages.success(request, "Profile updated.")
    return render(request, "restaurant/profile.html", {"profile": profile})


@login_required
def add_review(request, slug):
    food = get_object_or_404(Food, slug=slug, availability=True)
    if request.method == "POST":
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.customer, review.food = request.user, food
            review.save()
            messages.success(request, "Thanks for reviewing our food.")
    return redirect("food_detail", slug=food.slug)


@login_required
def invoice_pdf(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related("items__food"), order_number=order_number, customer=request.user)
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{order.invoice.invoice_number}.pdf"'
    document = SimpleDocTemplate(response, pagesize=A4, rightMargin=0.6 * inch, leftMargin=0.6 * inch, topMargin=0.6 * inch, bottomMargin=0.6 * inch)
    styles = getSampleStyleSheet()
    content = [Paragraph("Hungry Restaurant", styles["Title"]), Paragraph("Dhangadhi, Kailali, Nepal · hungryrestaurant@gmail.com", styles["Normal"]), Spacer(1, 16), Paragraph(f"Invoice {order.invoice.invoice_number}", styles["Heading2"]), Paragraph(f"Order: {order.order_number}<br/>Customer: {order.customer_name}<br/>Payment: {order.get_payment_method_display()}", styles["Normal"]), Spacer(1, 16)]
    rows = [["Item", "Quantity", "Price", "Subtotal"]] + [[i.food.name, str(i.quantity), f"Rs. {i.price}", f"Rs. {i.subtotal}"] for i in order.items.all()]
    rows += [["", "", "Subtotal", f"Rs. {order.subtotal}"], ["", "", "Delivery", f"Rs. {order.delivery_charge}"], ["", "", "Grand Total", f"Rs. {order.total}"]]
    table = Table(rows, colWidths=[3.2 * inch, 0.8 * inch, 1.1 * inch, 1.1 * inch])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9d75f")), ("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey), ("ALIGN", (1, 1), (-1, -1), "RIGHT"), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    content.append(table)
    document.build(content)
    return response


def is_restaurant_admin(user):
    return user.is_authenticated and user.is_staff


@user_passes_test(is_restaurant_admin, login_url="restaurant_login")
def restaurant_dashboard(request):
    orders = Order.objects.all()
    return render(request, "restaurant/dashboard.html", {"orders": orders[:10], "statuses": Order.STATUSES, "total_orders": orders.count(), "pending_orders": orders.filter(status="pending").count(), "customers": CustomerProfile.objects.count(), "foods": Food.objects.count(), "sales": orders.exclude(status="cancelled").aggregate(total=Sum("total"))["total"] or 0})


@user_passes_test(is_restaurant_admin, login_url="restaurant_login")
def admin_order_status(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    if request.method == "POST":
        status = request.POST.get("status")
        if status in dict(Order.STATUSES):
            order.status = status
            order.save(update_fields=["status", "updated_at"])
            Notification.objects.create(customer=order.customer, title="Order status updated", message=f"{order.order_number} is now {order.get_status_display()}.")
    return redirect("restaurant_dashboard")


def restaurant_login(request):
    if request.method == "POST":
        user = authenticate(request, username=request.POST.get("username"), password=request.POST.get("password"))
        if user and user.is_staff:
            login(request, user)
            return redirect("restaurant_dashboard")
        messages.error(request, "Restaurant admin credentials required.")
    return render(request, "restaurant/admin_login.html")
