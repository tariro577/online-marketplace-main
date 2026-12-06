from django.db.models import Count, Q
from django.shortcuts import render, redirect
from item.models import Item, Category
from .forms import SignupForm


# Create your views here.
def index(request):
    items = (
        Item.objects.visible()
        .filter(is_sold=False)
        .select_related("category")
        .order_by("-created_at")[0:6]
    )
    categories = Category.objects.annotate(
        available_count=Count(
            "items",
            filter=Q(
                items__is_sold=False,
                items__is_removed=False,
                items__created_by__is_active=True,
            ),
        )
    )
    return render(
        request,
        "core/index.html",
        {
            "categories": categories,
            "items": items,
        },
    )


def contact(request):
    return render(request, "core/contact.html")


def signup(request):
    if request.method == "POST":
        form = SignupForm(request.POST)

        if form.is_valid():
            form.save()
            return redirect("/login/")
    else:
        form = SignupForm()

    return render(
        request,
        "core/signup.html",
        {
            "form": form,
        },
    )
