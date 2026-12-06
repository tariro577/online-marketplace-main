from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Prefetch
from django.shortcuts import render, redirect

from cart.cart import Cart
from moderation.services import unavailable_items
from payment.services import unready_items
from .tasks import order_created

from .forms import OrderCreateForm
from .models import OrderItem


# Create your views here.
@login_required
def history(request):
    orders = request.user.orders.prefetch_related(
        Prefetch("items", queryset=OrderItem.objects.select_related("product"))
    )
    return render(request, "orders/order/history.html", {"orders": orders})


@login_required
def order_create(request):
    cart = Cart(request)
    if request.method == "POST":
        cart_items = [entry["item"] for entry in cart]

        # removed listings and suspended sellers' listings can't be bought
        unavailable = unavailable_items(cart_items)
        if unavailable:
            names = ", ".join(item.name for item in unavailable)
            messages.error(
                request,
                f"Some listings in your cart are no longer available. Remove "
                f"these items to check out: {names}.",
            )
            return redirect("cart:cart_detail")

        # every seller in the cart must be able to receive their share
        blocked = unready_items(cart_items)
        if blocked:
            names = ", ".join(item.name for item in blocked)
            messages.error(
                request,
                f"Some sellers aren't accepting payments yet. Remove these "
                f"items to check out: {names}.",
            )
            return redirect("cart:cart_detail")

        form = OrderCreateForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.user = request.user
            order.save()
            for item in cart:
                OrderItem.objects.create(
                    order=order,
                    product=item["item"],
                    price=item["price"],
                    quantity=item["quantity"],
                )
            # clear the cart
            cart.clear()

            # launch asynchronous task
            order_created.delay(order.id)

            # set the order in the session
            request.session["order_id"] = order.id

            # redirect for payment
            return redirect("payment:process")
    else:
        form = OrderCreateForm()
    return render(
        request,
        "orders/order/create.html",
        {
            "cart": cart,
            "form": form,
        },
    )
