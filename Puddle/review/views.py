from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from item.models import Item
from orders.models import OrderItem

from .forms import ReviewForm
from .models import Review
from .services import invalidate_seller_rating


def _paid_order_for(item, user):
    """The order that completed `item`'s purchase for `user`, or None.

    An item can only be bought once (it drops out of browsing once sold), so
    at most one paid order can ever match here.
    """
    order_item = (
        OrderItem.objects.filter(product=item, order__user=user, order__paid=True)
        .select_related("order")
        .first()
    )
    return order_item.order if order_item else None


# Create your views here.
@login_required
def new(request, item_pk):
    item = get_object_or_404(Item, pk=item_pk)
    seller = item.created_by

    if seller == request.user:
        raise Http404

    order = _paid_order_for(item, request.user)
    if order is None:
        raise Http404

    if Review.objects.filter(order=order, seller=seller).exists():
        raise Http404

    if request.method == "POST":
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.order = order
            review.seller = seller
            review.reviewer = request.user
            review.save()

            invalidate_seller_rating(seller.id)

            return redirect("item:detail", pk=item.id)
    else:
        form = ReviewForm()

    return render(
        request,
        "review/new.html",
        {
            "form": form,
            "item": item,
            "seller": seller,
        },
    )
