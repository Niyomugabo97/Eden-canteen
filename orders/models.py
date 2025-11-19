# orders/models.py
from django.db import models
from django.contrib.auth.models import User
from .firebase_helper import send_to_firebase
from django.contrib import admin
from .firebase import firebase_db


# ========================
# CATEGORY MODEL
# ========================
class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ['name']

    def __str__(self):
        return self.name


# ========================
# ITEM MODEL
# ========================
class Item(models.Model):
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    price = models.DecimalField(max_digits=8, decimal_places=2)
    available = models.BooleanField(default=True)
    image = models.ImageField(upload_to='items/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    @property
    def image_url(self):
        try:
            return self.image.url
        except:
            return '/static/img/placeholder.png'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        data = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "price": float(self.price),
            "category": self.category.name if self.category else None,
            "available": self.available,
            "image_url": self.image.url if self.image else None,
            "created_at": str(self.created_at),
        }
        send_to_firebase("items", data)


# ========================
# ORDER MODEL
# ========================
class Order(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("preparing", "Preparing"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    full_name = models.CharField(max_length=200)
    phone = models.CharField(max_length=30)
    address = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Order #{self.id} - {self.full_name}"

    def calculate_total(self):
        total = sum(item.get_subtotal() for item in self.items.all())
        self.total_price = total
        self.save()
        return total

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        data = {
            "order_id": self.id,
            "user": self.user.username if self.user else None,
            "full_name": self.full_name,
            "phone": self.phone,
            "address": self.address,
            "status": self.status,
            "total_price": float(self.total_price),
            "created_at": str(self.created_at),
        }
        send_to_firebase("orders", data)


# ========================
# ORDER ITEM MODEL
# ========================
class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    item = models.ForeignKey(Item, on_delete=models.SET_NULL, null=True)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=8, decimal_places=2)

    def get_subtotal(self):
        return self.quantity * self.price

    def __str__(self):
        return f"{self.quantity} x {self.item.name}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        data = {
            "order_id": self.order.id,
            "item": self.item.name if self.item else None,
            "quantity": self.quantity,
            "price": float(self.price),
            "subtotal": float(self.get_subtotal()),
        }
        send_to_firebase("order_items", data)


# ========================
# PAYMENT MODEL
# ========================
class Payment(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="payments")
    method = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    currency = models.CharField(max_length=10, default="RWF")
    status = models.CharField(max_length=12, default="pending")
    provider_payment_id = models.CharField(max_length=100, null=True, blank=True)
    provider_raw = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "payments"
        ordering = ['-created_at']

    def __str__(self):
        return f"Payment for Order #{self.order.id}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        data = {
            "order_id": self.order.id,
            "method": self.method,
            "amount": float(self.amount),
            "currency": self.currency,
            "status": self.status,
            "payment_id": self.provider_payment_id,
            "created_at": str(self.created_at),
        }
        send_to_firebase("payments", data)


# ========================
# MESSAGE MODEL
# ========================
class Message(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    name = models.CharField(max_length=200)
    message = models.TextField()
    reply = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    replied_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Message from {self.name}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        data = {
            "id": self.id,
            "user": self.user.username if self.user else None,
            "name": self.name,
            "message": self.message,
            "reply": self.reply,
            "created_at": str(self.created_at),
            "replied_at": str(self.replied_at),
        }
        send_to_firebase("messages", data)

# orders/models.py
# models.py
from django.db import models

class FirebaseMessage(models.Model):
    class Meta:
        managed = False  # Django won’t try to create a database table
        verbose_name = "Firebase Message"
        verbose_name_plural = "Firebase Messages"




# Firebase Messages Admin (read-only)
class FirebaseMessagesAdmin(admin.ModelAdmin):
    change_list_template = "orders/admin_messages.html"

    def changelist_view(self, request, extra_context=None):
        ref = firebase_db.child("messages")
        messages = ref.get()

        if messages:
            messages_list = [{"id": key, **value} for key, value in messages.items()]
        else:
            messages_list = []

        extra_context = extra_context or {}
        extra_context["messages"] = messages_list
        return super().changelist_view(request, extra_context=extra_context)

# Register the dummy FirebaseMessage model
admin.site.register(FirebaseMessage, FirebaseMessagesAdmin)
