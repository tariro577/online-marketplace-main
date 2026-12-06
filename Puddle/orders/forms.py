from django import forms

from core.forms import StyledFormMixin

from .models import Order


class OrderCreateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Order
        fields = [
            "first_name",
            "last_name",
            "email",
            "address",
            "postal_code",
            "city",
        ]
