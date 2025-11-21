from datetime import datetime

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.db.models import Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .firebase import firebase_db
from .forms import CustomUserCreationForm, ItemForm, LoginForm, OrderForm
from .models import Category, Item, Message, Order

# ============================
# MENU & CATEGORY DISPLAY
# ============================


def menu(request):
    categories = Category.objects.all()
    items = Item.objects.all()
    query = request.GET.get("q")
    if query:
        items = items.filter(Q(name__icontains=query) | Q(description__icontains=query))
    return render(
        request, "orders/menu_list.html", {"categories": categories, "items": items}
    )


def category_items(request, category_id):
    category = get_object_or_404(Category, id=category_id)
    items = Item.objects.filter(category=category)
    return render(
        request, "orders/category_items.html", {"category": category, "items": items}
    )


def item_detail(request, item_id):
    item = get_object_or_404(Item, id=item_id)
    return render(request, "orders/item_detail.html", {"item": item})


# ============================
# CART FUNCTIONALITY (session-based)
# ============================


def _get_cart(request):
    return request.session.setdefault("cart", {})


@login_required
def add_to_cart(request, item_id):
    item = get_object_or_404(Item, id=item_id)
    cart = _get_cart(request)
    key = str(item_id)
    cart[key] = cart.get(key, 0) + 1
    request.session.modified = True

    # AJAX response
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        total_quantity = sum(cart.values())
        return JsonResponse(
            {
                "cart_quantity": total_quantity,
                "message": f"✅ {item.name} added to your cart. Go to cart to process the order.",
            }
        )

    # Normal redirect
    messages.success(
        request, f"{item.name} added to your cart. Go to cart to process the order."
    )
    return redirect("orders:menu")


@login_required
def view_cart(request):
    cart = _get_cart(request)
    cart_items = []
    total_price = 0
    for item_id_str, qty in cart.items():
        try:
            product = Item.objects.get(pk=int(item_id_str))
        except Item.DoesNotExist:
            continue
        subtotal = product.price * qty
        total_price += subtotal
        cart_items.append({"item": product, "quantity": qty, "subtotal": subtotal})
    return render(
        request, "orders/cart.html", {"cart_items": cart_items, "total": total_price}
    )


@login_required
def remove_from_cart(request, item_id):
    cart = _get_cart(request)
    key = str(item_id)
    if key in cart:
        del cart[key]
        request.session.modified = True
        messages.success(request, "Item removed from your cart.")
    return redirect("orders:view-cart")


def cart_count(request):
    cart = request.session.get("cart", {})
    total_quantity = sum(cart.values())
    return {"cart_quantity": total_quantity}


# ============================
# ORDER FUNCTIONALITY
# ============================


@login_required
def place_order(request):
    cart = _get_cart(request)
    if not cart:
        messages.warning(request, "Your cart is empty.")
        return redirect("orders:menu")

    order = Order.objects.create(
        user=request.user, full_name=request.user.username, phone="N/A", address="N/A"
    )
    total = 0
    from .models import OrderItem

    for item_id_str, qty in cart.items():
        try:
            product = Item.objects.get(pk=int(item_id_str))
        except Item.DoesNotExist:
            continue
        total += product.price * qty
        OrderItem.objects.create(
            order=order, item=product, quantity=qty, price=product.price
        )
    order.total_price = total
    order.save()
    request.session["cart"] = {}
    request.session.modified = True
    messages.success(request, "Order placed successfully!")
    return redirect("orders:view-orders")


@login_required
def view_orders(request):
    orders = Order.objects.filter(user=request.user).order_by("-created_at")
    return render(request, "orders/order_list.html", {"orders": orders})


@login_required
def cancel_order(request, order_id):
    if request.method != "POST":
        return redirect("orders:view-orders")
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    if order.status in ["pending", "preparing"]:
        order.status = "cancelled"
        order.save()
        messages.success(request, f"Order #{order.id} has been cancelled.")
    else:
        messages.error(request, "This order cannot be cancelled.")
    return redirect("orders:view-orders")


# ============================
# AUTHENTICATION
# ============================


def register_user(request):
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            try:
                user = form.save()
                login(request, user)
                messages.success(
                    request, "✅ Account created successfully! Welcome aboard."
                )
                return redirect("orders:menu")
            except Exception as e:
                messages.error(request, str(e))
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"{field.capitalize()}: {error}")
    else:
        form = CustomUserCreationForm()
    return render(request, "registration/signup.html", {"form": form})


def login_user(request):
    if request.method == "POST":
        # AuthenticationForm expects the request as the first argument
        form = LoginForm(request, request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            return redirect("orders:menu")
        else:
            messages.error(request, "Invalid email or password.")
    else:
        form = LoginForm(request)
    return render(request, "registration/login.html", {"form": form})


def logout_user(request):
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("orders:login")


# ============================
# CHECKOUT PAGE
# ============================


@login_required
def checkout(request):
    cart = _get_cart(request)
    if not cart:
        messages.warning(request, "Your cart is empty.")
        return redirect("orders:menu")

    cart_items = []
    total_price = 0
    for item_id_str, qty in cart.items():
        product = get_object_or_404(Item, pk=int(item_id_str))
        subtotal = product.price * qty
        total_price += subtotal
        cart_items.append({"item": product, "quantity": qty, "subtotal": subtotal})

    if request.method == "POST":
        form = OrderForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.user = request.user
            order.total_price = total_price
            order.save()
            from .models import OrderItem

            for row in cart_items:
                OrderItem.objects.create(
                    order=order,
                    item=row["item"],
                    quantity=row["quantity"],
                    price=row["item"].price,
                )
            request.session["cart"] = {}
            request.session.modified = True
            messages.success(request, f"Order #{order.id} placed successfully!")
            return redirect("orders:order_success", order_id=order.id)
    else:
        form = OrderForm(initial={"full_name": request.user.username})

    return render(
        request,
        "orders/checkout.html",
        {
            "cart_items": cart_items,
            "total_price": total_price,
            "form": form,
        },
    )


def order_success(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    if request.user.is_authenticated and order.user and order.user != request.user:
        return redirect("orders:view-orders")
    order_items = order.items.select_related("item").all()
    payment = (
        order.payments.order_by("-created_at").first()
        if hasattr(order, "payments")
        else None
    )
    return render(
        request,
        "orders/order_success.html",
        {
            "order": order,
            "order_items": order_items,
            "payment": payment,
        },
    )


# ============================
# ADMIN DASHBOARD
# ============================


@staff_member_required
def dashboard_home(request):
    items = Item.objects.all().order_by("-created_at")
    orders = Order.objects.prefetch_related("items__item").order_by("-created_at")
    stats = {
        "items": items.count(),
        "orders": orders.count(),
        "pending": orders.filter(status__in=["pending", "preparing"]).count(),
        "revenue": orders.aggregate(total=Sum("total_price"))["total"] or 0,
    }
    return render(
        request,
        "dashboard/dashboard.html",
        {"items": items, "orders": orders, "stats": stats},
    )


@staff_member_required
def add_item(request):
    if request.method == "POST":
        form = ItemForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Item added successfully!")
            return redirect("orders:dashboard_home")
    else:
        form = ItemForm()
    return render(request, "dashboard/add_item.html", {"form": form})


@staff_member_required
def edit_item(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    if request.method == "POST":
        form = ItemForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, "Item updated successfully!")
            return redirect("orders:dashboard_home")
    else:
        form = ItemForm(instance=item)
    return render(request, "dashboard/edit_item.html", {"form": form, "item": item})


@staff_member_required
def delete_item(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    item.delete()
    messages.success(request, "Item deleted successfully!")
    return redirect("orders:dashboard_home")


@staff_member_required
def order_dashboard(request):
    orders = Order.objects.prefetch_related("items__item").order_by("-created_at")
    return render(request, "dashboard/order_dashboard.html", {"orders": orders})


@staff_member_required
def update_order(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    if request.method == "POST":
        status = request.POST.get("status")
        if status in dict(Order.STATUS_CHOICES).keys():
            order.status = status
            order.save()
            messages.success(request, f"Order #{order.id} updated successfully.")
        return redirect("orders:manage_orders")
    return render(request, "orders/update_order.html", {"order": order})


@staff_member_required
def delete_order(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    order.delete()
    messages.success(request, f"Order #{order.id} deleted successfully.")
    return redirect("orders:manage_orders")


# MANAGE USERS
# ============================


@user_passes_test(lambda u: u.is_superuser)
def manage_users(request):
    users = User.objects.exclude(is_superuser=True)
    return render(request, "dashboard/manage_users.html", {"users": users})


@user_passes_test(lambda u: u.is_superuser)
def make_admin(request, user_id):
    user = User.objects.get(id=user_id)
    user.is_staff = True
    user.save()
    return redirect("orders:manage_users")


def make_superuser(request, user_id):
    if request.user.is_superuser:
        user = User.objects.get(pk=user_id)
        user.is_staff = True
        user.is_superuser = True
        user.save()
        messages.success(request, f"{user.username} is now a superuser!")
    else:
        messages.error(request, "You do not have permission to do that.")
    return redirect("orders:dashboard_home")


# ============================
# SEND MESSAGE (Firebase)
# ============================


@login_required
def send_message(request):
    user_email = request.user.email if request.user.is_authenticated else None
    user_name = request.user.username if request.user.is_authenticated else None

    if request.method == "POST":
        name = request.POST.get("name")
        email = request.POST.get("email")
        telephone = request.POST.get("telephone")
        message_text = request.POST.get("message")

        # Save message to Firebase
        messages_ref = firebase_db.child("messages")
        messages_ref.push(
            {
                "name": name,
                "email": email,
                "telephone": telephone,
                "user": user_name,
                "message": message_text,
                "reply": "",
                "created_at": str(datetime.now()),
                "replied_at": "",
            }
        )
        messages.success(request, "Your message has been sent successfully!")
        return redirect("orders:send_message")

    # Get only messages sent by this user
    all_messages = firebase_db.child("messages").get()
    user_messages = []
    if all_messages:
        for key, value in all_messages.items():
            if value.get("email") == user_email or value.get("user") == user_name:
                user_messages.append({"id": key, **value})

    return render(request, "orders/sendMessage.html", {"user_messages": user_messages})


# ============================
# ADMIN: MESSAGES
# ============================


@staff_member_required
def admin_messages(request):
    # Fetch messages from Firebase
    ref = firebase_db.child("messages")
    messages = ref.get()

    if messages:
        messages_list = [{"id": key, **value} for key, value in messages.items()]
    else:
        messages_list = []

    # Use a non-conflicting context name so we don't override Django's
    # built-in `messages` context (used by the flash message system).
    context = {"firebase_messages": messages_list}

    # Use the correct template path
    return render(request, "dashboard/admin_messages.html", context)


@staff_member_required
def reply_message(request, msg_id):
    # Reference to the specific message in Firebase
    msg_ref = firebase_db.child("messages").child(msg_id)
    message_data = msg_ref.get()

    if not message_data:
        messages.error(request, "Message not found!")
        return redirect("orders:admin_messages")

    if request.method == "POST":
        reply_text = request.POST.get("reply")
        # Update the reply and replied_at timestamp in Firebase
        msg_ref.update({"reply": reply_text, "replied_at": str(datetime.now())})
        messages.success(
            request, f"Replied to {message_data.get('name')} successfully!"
        )
        return redirect("orders:admin_messages")

    # Pass message data to the template
    message_data["id"] = msg_id  # so you can use msg.id in the template if needed
    return render(request, "orders/reply_message.html", {"message": message_data})


def delete_message(request, message_id):
    # Reference to the specific message in Firebase
    msg_ref = firebase_db.child("messages").child(message_id)
    message_data = msg_ref.get()

    if not message_data:
        messages.error(request, "Message not found!")
    else:
        msg_ref.delete()
        messages.success(
            request, f"Deleted message from {message_data.get('name')} successfully!"
        )

    return redirect("orders:admin_messages")


def order_success(request, order_id):
    order = get_object_or_404(Order, pk=order_id)

    # Prevent other users from viewing this order
    if request.user.is_authenticated and order.user and order.user != request.user:
        return redirect("orders:view-orders")

    # Get order items
    order_items = order.items.select_related("item").all()

    # Add subtotal for each item
    for oi in order_items:
        oi.subtotal = oi.quantity * oi.price

    # Get latest payment if exists
    payment = (
        order.payments.order_by("-created_at").first()
        if hasattr(order, "payments")
        else None
    )

    context = {
        "order": order,
        "order_items": order_items,
        "payment": payment,
    }
    return render(request, "orders/order_success.html", context)
