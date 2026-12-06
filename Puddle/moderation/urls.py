from django.urls import path

from . import views

app_name = "moderation"

urlpatterns = [
    path("item/<int:item_pk>/new/", views.report, name="report"),
]
