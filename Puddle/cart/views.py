from django.contrib import messages
from django.shortcuts import render, get_object_or_404, redirect
from django.views.decorators.http import require_POST

from item.models import Item
from payment.services import can_accept_payments

from .cart import Cart
from .forms import CartAddItemForm


# Create your views here.
@require_POST
def cart_add(request, item_id):
    cart = Cart(request)
    item = get_object_or_404(Item.objects.visible(), id=item_id)

    if not can_accept_payments(item.created_by):
        messages.error(request, "This seller isn't accepting payments yet.")
        return redirect("item:detail", pk=item.id)

    form = CartAddItemForm(request.POST)
    if form.is_valid():
        cd = form.cleaned_data
        cart.add(
            item=item,
            quantity=cd["quantity"],
            override_quantity=cd["override"],
        )

    return redirect("cart:cart_detail")


@require_POST
def cart_remove(request, item_id):
    cart = Cart(request)
    item = get_object_or_404(Item, id=item_id)
    cart.remove(item)

    return redirect("cart:cart_detail")


def cart_detail(request):
    cart = Cart(request)
    for item in cart:
        # a per-line auto_id keeps each row's quantity select id unique
        item["update_quantity_form"] = CartAddItemForm(
            initial={"quantity": item["quantity"], "override": True},
            auto_id=f"cart_{item['item'].id}_%s",
        )
    return render(
        request,
        "cart/detail.html",
        {"cart": cart},
    )
