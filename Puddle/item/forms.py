from django import forms

from core.forms import StyledFormMixin

from .models import Category, Item

SORT_CHOICES = (
    ("newest", "Newest"),
    ("price_asc", "Price: low to high"),
    ("price_desc", "Price: high to low"),
)


class BrowseFilterForm(StyledFormMixin, forms.Form):
    query = forms.CharField(
        label="Keyword",
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Search listings"}),
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.all(),
        required=False,
        empty_label="All categories",
    )
    min_price = forms.DecimalField(
        label="Min price",
        required=False,
        min_value=0,
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"placeholder": "0.00"}),
    )
    max_price = forms.DecimalField(
        label="Max price",
        required=False,
        min_value=0,
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"placeholder": "Any"}),
    )
    sort = forms.ChoiceField(label="Sort by", choices=SORT_CHOICES, required=False)

    def clean(self):
        cleaned_data = super().clean()
        # A stale category link or a hand-edited sort value is ignored
        # quietly; only the price fields report their errors to the visitor.
        for name in ("category", "sort"):
            self._errors.pop(name, None)

        min_price = cleaned_data.get("min_price")
        max_price = cleaned_data.get("max_price")
        if min_price is not None and max_price is not None and min_price > max_price:
            # Neither bound is trustworthy once the range is inverted, so the
            # listing falls back to no price filter at all.
            cleaned_data.pop("min_price", None)
            self.add_error("max_price", "Max price must be at least the min price.")
        return cleaned_data


class NewItemForm(StyledFormMixin, forms.ModelForm):
    image = forms.ImageField(widget=forms.FileInput)

    class Meta:
        model = Item
        fields = (
            "category",
            "name",
            "description",
            "price",
            "image",
        )


class EditItemForm(StyledFormMixin, forms.ModelForm):
    # Required, but FileField.clean keeps the stored image when no new file is uploaded.
    image = forms.ImageField(widget=forms.FileInput)

    class Meta:
        model = Item
        fields = (
            "name",
            "description",
            "price",
            "image",
            "is_sold",
        )
