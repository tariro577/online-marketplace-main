from django.urls import path

from . import views

app_name = "favorite"

urlpatterns = [
    path("", views.saved_list, name="list"),
    path("item/<int:item_pk>/toggle/", views.toggle, name="toggle"),
]
