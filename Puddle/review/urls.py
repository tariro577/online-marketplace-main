from django.urls import path

from . import views

app_name = "review"

urlpatterns = [
    path("item/<int:item_pk>/new/", views.new, name="new"),
]
