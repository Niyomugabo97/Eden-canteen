# orders/admin.py
from django.contrib import admin
from django.shortcuts import render
from django.urls import path

from .firebase import firebase_db  # import your Firebase reference
from .models import Category, Item, Message, Order, OrderItem


# -----------------------------
# Order and OrderItem Admin
# -----------------------------
class OrderItemInline(admin.TabularInline):
    model = OrderItem
    fields = ("item", "quantity", "price")
    readonly_fields = ("price",)
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "full_name",
        "phone",
        "address",
        "created_at",
        "status",
        "total_price",
        "items_summary",
    )
    list_filter = ("status", "created_at")
    search_fields = ("full_name", "phone", "address", "user__username")
    inlines = [OrderItemInline]

    def items_summary(self, obj):
        items = obj.items.select_related("item").all()
        parts = []
        for oi in items:
            item_name = oi.item.name if oi.item else "(deleted item)"
            parts.append(f"{item_name} x{oi.quantity}")
        return ", ".join(parts)

    items_summary.short_description = "Items"


# -----------------------------
# Register Category, Item, Message
# -----------------------------
admin.site.register(Category)
admin.site.register(Item)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "user",
        "message",
        "reply",
        "created_at",
        "replied_at",
    )
    search_fields = ("name", "user__username", "message", "reply")
    readonly_fields = ("created_at", "replied_at")


# -----------------------------
# Custom Admin View for Firebase Messages
# -----------------------------
class FirebaseAdminMixin:
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "messages/",  # /admin/messages/
                self.admin_site.admin_view(self.firebase_messages_view),
                name="firebase_messages",
            ),
        ]
        return custom_urls + urls

    def firebase_messages_view(self, request):
        ref = firebase_db.child("messages")
        messages = ref.get() or {}
        messages_list = [{"id": key, **value} for key, value in messages.items()]

        # Use a different key to avoid clobbering Django's `messages`
        context = dict(
            self.admin_site.each_context(request),
            firebase_messages=messages_list,
        )
        return render(request, "dashboard/admin_messages.html", context)


# -----------------------------
# Register a dummy model to attach Firebase admin
# -----------------------------
from django.db import models


class DummyFirebaseMessage(models.Model):
    class Meta:
        managed = False
        verbose_name = "Firebase Message"
        verbose_name_plural = "Firebase Messages"


@admin.register(DummyFirebaseMessage)
class DummyFirebaseMessageAdmin(FirebaseAdminMixin, admin.ModelAdmin):
    change_list_template = "dashboard/admin_messages.html"
