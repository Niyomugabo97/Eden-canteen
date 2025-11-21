# orders/urls.py
from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("", views.menu, name="menu"),
    path("category/<int:category_id>/", views.category_items, name="category_items"),
    path("item/<int:item_id>/", views.item_detail, name="item_detail"),
    # cart
    path("cart/add/<int:item_id>/", views.add_to_cart, name="add_to_cart"),
    path("cart/", views.view_cart, name="view-cart"),
    path("cart/remove/<int:item_id>/", views.remove_from_cart, name="remove_from_cart"),
    path("cart/count/", views.cart_count, name="cart_count"),
    # orders
    path("place-order/", views.place_order, name="place_order"),
    path("orders/", views.view_orders, name="view-orders"),
    path("orders/cancel/<int:order_id>/", views.cancel_order, name="cancel_order"),
    # checkout
    path("checkout/", views.checkout, name="checkout"),
    path("order/success/<int:order_id>/", views.order_success, name="order_success"),
    # auth
    path("signup/", views.register_user, name="signup"),
    path("login/", views.login_user, name="login"),
    path("logout/", views.logout_user, name="logout"),
        path("messages/", views.send_message, name="send_message"),
    # admin dashboard
    path("dashboard/", views.dashboard_home, name="dashboard_home"),
    path("dashboard/add-item/", views.add_item, name="add_item"),
    path("dashboard/edit-item/<int:item_id>/", views.edit_item, name="edit_item"),
    path("dashboard/delete-item/<int:item_id>/", views.delete_item, name="delete_item"),
    path("dashboard/orders/", views.order_dashboard, name="manage_orders"),
    path(
        "dashboard/order/update/<int:order_id>/",
        views.update_order,
        name="update_order",
    ),
    path(
        "dashboard/order/delete/<int:order_id>/",
        views.delete_order,
        name="delete_order",
    ),
    # user management
    path("dashboard/users/", views.manage_users, name="manage_users"),
    path(
        "dashboard/users/make-admin/<int:user_id>/", views.make_admin, name="make_admin"
    ),
    path(
        "dashboard/users/make-super/<int:user_id>/",
        views.make_superuser,
        name="make_super",
    ),
    # firebase messages
    path("messages/send/", views.send_message, name="send_message"),
    path("dashboard/messages/", views.admin_messages, name="admin_messages"),
    path(
        "dashboard/messages/reply/<str:msg_id>/",
        views.reply_message,
        name="reply_message",
    ),
    path(
        "dashboard/messages/delete/<str:message_id>/",
        views.delete_message,
        name="delete_message",
    ),
]
