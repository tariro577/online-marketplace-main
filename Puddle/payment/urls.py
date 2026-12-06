from django.urls import path
from . import views, webhooks

app_name = "payment"

urlpatterns = [
    path("process/", views.payment_process, name="process"),
    path("completed/", views.payment_completed, name="completed"),
    path("canceled/", views.payment_canceled, name="canceled"),
    path("webhook/", webhooks.stripe_webhook, name="stripe-webhook"),
    path("connect/", views.connect_start, name="connect_start"),
    path("connect/refresh/", views.connect_refresh, name="connect_refresh"),
    path("connect/return/", views.connect_return, name="connect_return"),
    path("connect/dashboard/", views.connect_dashboard, name="connect_dashboard"),
    path(
        "webhook/connect/",
        webhooks.stripe_connect_webhook,
        name="stripe-connect-webhook",
    ),
]
