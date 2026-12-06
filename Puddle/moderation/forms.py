from django import forms

from core.forms import StyledFormMixin

from .models import ListingReport


class ListingReportForm(StyledFormMixin, forms.ModelForm):
    reason = forms.CharField(
        label="What's wrong with this listing?",
        max_length=1000,
        strip=True,
        widget=forms.Textarea(attrs={"rows": 5}),
    )

    class Meta:
        model = ListingReport
        fields = ("reason",)
