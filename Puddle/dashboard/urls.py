from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path(
        "",
        views.index,
        name="index",
    ),
    path(
        "sold/",
        views.sold_items,
        name="sold_items",
    ),
]
