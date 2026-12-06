from django import forms

from core.forms import StyledFormMixin

from .models import Review


class ReviewForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Review
        fields = ("rating", "comment")
        labels = {"rating": "Rating (1-5)"}
        widgets = {
            "rating": forms.Select(choices=[(n, n) for n in range(1, 6)]),
        }
