from django.db.models import Prefetch
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from item.models import Item
from orders.models import Order, OrderItem
from payment.models import SellerAccount, SellerPayout
from review.models import Review
from review.services import seller_rating_summary

# Create your views here.


@login_required
def index(request):
    # Build a cache key specific to the logged-in user to avoid conflicts with other users' data
    cache_key = f"user_{request.user.id}_all_items"
    items = cache.get(cache_key)

    if not items:
        # If cache is empty, retrieve the items from the database
        items = Item.objects.filter(created_by=request.user)

        # Cache the items with a timeout (1 hour)
        cache.set(cache_key, items, timeout=3600)  # Cache for 1 hour

    seller_rating = seller_rating_summary(request.user.id)
    reviews = Review.objects.filter(seller=request.user).select_related("reviewer")
    # read fresh every time - never part of the cached items value
    seller_account = SellerAccount.objects.filter(user=request.user).first()

    return render(
        request,
        "dashboard/index.html",
        {
            "items": items,
            "seller_rating": seller_rating,
            "reviews": reviews,
            "seller_account": seller_account,
        },
    )


@login_required
def sold_items(request):
    orders = (
        Order.objects.filter(items__product__created_by=request.user)
        .distinct()
        .prefetch_related(
            Prefetch(
                "items",
                queryset=OrderItem.objects.filter(
                    product__created_by=request.user
                ).select_related("product"),
            ),
            # only this seller's own payout, never another seller's
            Prefetch(
                "payouts",
                queryset=SellerPayout.objects.filter(seller=request.user),
                to_attr="my_payouts",
            ),
        )
    )
    return render(request, "dashboard/sold_items.html", {"orders": orders})
