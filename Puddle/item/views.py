from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.core.cache import cache
from django.core.paginator import Paginator
from django.http import Http404
from django.urls import reverse

from cart.forms import CartAddItemForm
from core.templatetags.ui import money
from orders.models import OrderItem
from payment.services import can_accept_payments
from review.models import Review
from review.services import seller_rating_summary

from .models import Item, Category
from .forms import BrowseFilterForm, NewItemForm, EditItemForm

ITEMS_CACHE_VERSION_KEY = "items_cache_version"

BROWSE_PAGE_SIZE = 12

BROWSE_ORDERINGS = {
    "newest": ("-created_at", "-id"),
    "price_asc": ("price", "-created_at"),
    "price_desc": ("-price", "-created_at"),
}


def _items_cache_version():
    """Current version tag for the browse-listing cache.

    Every `all_items_*` key below folds this in, so bumping it (see
    `_bump_items_cache_version`) invalidates every cached query/category/user
    combination at once, without the write paths needing to know which
    combinations are actually cached.
    """
    version = cache.get(ITEMS_CACHE_VERSION_KEY)
    if version is None:
        version = 1
        cache.set(ITEMS_CACHE_VERSION_KEY, version, timeout=None)
    return version


def _bump_items_cache_version():
    """Invalidate every cached browse-listing variant."""
    try:
        cache.incr(ITEMS_CACHE_VERSION_KEY)
    except ValueError:
        # Key doesn't exist yet (nothing has read the listing cache since
        # the last full cache clear) - seed it past the default so any
        # already-cached version-less lookups still miss.
        cache.set(ITEMS_CACHE_VERSION_KEY, 2, timeout=None)


def _refuse_removed_change(request, item):
    """Removed listings are moderation evidence, so sellers can't change them."""
    messages.error(
        request, "This listing was removed by moderators and can't be changed."
    )
    return redirect("item:detail", pk=item.id)


def _browse_url_without(request, *keys):
    """The current browse URL minus the given filter keys and `page`."""
    params = request.GET.copy()
    for key in (*keys, "page"):
        params.pop(key, None)
    url = reverse("item:items")
    query_string = params.urlencode()
    return f"{url}?{query_string}" if query_string else url


def _active_filters(request, query, category, min_price, max_price):
    """One removable chip (label plus removal URL) per applied filter."""
    filters = []
    if query:
        filters.append(
            {"label": f"Keyword: {query}", "url": _browse_url_without(request, "query")}
        )
    if category:
        filters.append(
            {"label": category.name, "url": _browse_url_without(request, "category")}
        )
    if min_price is not None and max_price is not None:
        price_label = f"{money(min_price)} to {money(max_price)}"
    elif min_price is not None:
        price_label = f"From {money(min_price)}"
    elif max_price is not None:
        price_label = f"Up to {money(max_price)}"
    else:
        price_label = None
    if price_label:
        filters.append(
            {
                "label": price_label,
                "url": _browse_url_without(request, "min_price", "max_price"),
            }
        )
    return filters


def items(request):
    form = BrowseFilterForm(request.GET)
    form.is_valid()
    # Only values that passed validation are applied; anything missing or
    # invalid is treated as unset.
    filters = form.cleaned_data
    query = filters.get("query", "")
    category = filters.get("category")
    min_price = filters.get("min_price")
    max_price = filters.get("max_price")
    sort = filters.get("sort") or "newest"

    cache_key = (
        f"all_items_{_items_cache_version()}_{query}_"
        f"{category.id if category else 0}_{min_price}_{max_price}_{sort}_"
        f"{request.user.id}"
    )
    items = cache.get(cache_key)
    if items is None:
        queryset = (
            Item.objects.visible().filter(is_sold=False).select_related("category")
        )
        if request.user.is_authenticated:
            # Anonymous users have no listings of their own to exclude, and
            # AnonymousUser isn't a real User row - excluding by it raises a
            # TypeError instead of matching nothing.
            queryset = queryset.exclude(created_by=request.user)
        if category:
            queryset = queryset.filter(category=category)
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query) | Q(description__icontains=query)
            )
        if min_price is not None:
            queryset = queryset.filter(price__gte=min_price)
        if max_price is not None:
            queryset = queryset.filter(price__lte=max_price)
        items = list(queryset.order_by(*BROWSE_ORDERINGS[sort]))
        cache.set(cache_key, items, timeout=300)  # Cache expires after 5 minutes

    categories = cache.get("categories")
    if not categories:
        categories = Category.objects.all()
        cache.set("categories", categories, timeout=3600)  # Cache categories for 1 hour

    page_obj = Paginator(items, BROWSE_PAGE_SIZE).get_page(request.GET.get("page"))

    return render(
        request,
        "item/items.html",
        {
            "form": form,
            # The same filters again with distinct field ids, for the
            # collapsible panel shown below the `lg` breakpoint.
            "mobile_form": BrowseFilterForm(request.GET, auto_id="mobile_%s"),
            "page_obj": page_obj,
            "result_count": page_obj.paginator.count,
            "active_filters": _active_filters(
                request, query, category, min_price, max_price
            ),
            "categories": categories,
        },
    )


def detail(request, pk):
    item = get_object_or_404(
        Item.objects.select_related("category", "created_by"), pk=pk
    )

    # Hidden listings stay reachable only for their seller and for staff,
    # who see a notice explaining why buyers can't.
    if not item.is_visible and not (
        request.user == item.created_by or request.user.is_staff
    ):
        raise Http404

    # Cache related items. The key folds in the browse version so a
    # moderation action that bumps it also drops lists holding that item.
    key = f"item_{item.id}_related_items_{_items_cache_version()}"
    related_items = cache.get(key)
    if not related_items:
        related_items = (
            Item.objects.visible()
            .filter(category=item.category, is_sold=False)
            .select_related("category")
            .exclude(pk=pk)[0:3]
        )
        cache.set(key, related_items, timeout=300)  # Cache related items for 1 hour

    cart_item_form = CartAddItemForm()
    seller_rating = seller_rating_summary(item.created_by_id)
    seller_listing_count = (
        Item.objects.visible()
        .filter(created_by_id=item.created_by_id, is_sold=False)
        .count()
    )

    # Only a buyer with a paid order for this exact item can rate its
    # seller, and only once per order/seller pair - see review.views.new,
    # which enforces the same rule server-side on submit.
    can_review = False
    existing_review = None
    is_favorited = False
    if request.user.is_authenticated and request.user != item.created_by:
        is_favorited = item.favorited_by.filter(user=request.user).exists()
        order_item = (
            OrderItem.objects.filter(
                product=item, order__user=request.user, order__paid=True
            )
            .select_related("order")
            .first()
        )
        if order_item:
            existing_review = Review.objects.filter(
                order=order_item.order, seller=item.created_by
            ).first()
            can_review = existing_review is None

    return render(
        request,
        "item/detail.html",
        {
            "item": item,
            "related_items": related_items,
            "cart_item_form": cart_item_form,
            "seller_rating": seller_rating,
            "seller_listing_count": seller_listing_count,
            "can_review": can_review,
            "existing_review": existing_review,
            "is_favorited": is_favorited,
            "seller_can_accept_payments": can_accept_payments(item.created_by),
        },
    )


@login_required
def new(request):
    if request.method == "POST":
        form = NewItemForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            item.created_by = request.user
            item.save()

            # Invalidate every cached browse-listing variant
            _bump_items_cache_version()

            return redirect("item:detail", pk=item.id)
    else:
        form = NewItemForm()

    return render(
        request,
        "item/form.html",
        {
            "form": form,
            "title": "New Item",
        },
    )


@login_required
def delete(request, pk):
    item = get_object_or_404(Item, pk=pk, created_by=request.user)

    if item.is_removed:
        return _refuse_removed_change(request, item)

    # Deleting would cascade away the order line that a payout is computed
    # from, so items that have been ordered stay put.
    if item.order_items.exists():
        messages.error(
            request, "This item is part of an order, so it can't be deleted."
        )
        return redirect("item:detail", pk=item.id)

    item.delete()

    # Invalidate every cached browse-listing variant
    _bump_items_cache_version()

    return redirect("dashboard:index")


@login_required
def edit(request, pk):
    item = get_object_or_404(Item, pk=pk, created_by=request.user)

    if item.is_removed:
        return _refuse_removed_change(request, item)

    if request.method == "POST":
        form = EditItemForm(request.POST, request.FILES, instance=item)

        if form.is_valid():
            form.save()

            # Invalidate every cached browse-listing variant, plus this
            # item's related-items cache
            cache.delete(f"item_{item.id}_related_items_{_items_cache_version()}")
            _bump_items_cache_version()

            return redirect("item:detail", pk=item.id)
    else:
        form = EditItemForm(instance=item)

    return render(
        request,
        "item/form.html",
        {
            "form": form,
            "title": "Edit Item",
        },
    )
