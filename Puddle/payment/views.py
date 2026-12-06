from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect
from django.shortcuts import render, redirect, get_object_or_404
from django.conf import settings
from django.urls import reverse
from django.views.decorators.http import require_POST
from decimal import Decimal
import logging
import stripe

from moderation.services import unavailable_items
from orders.models import Order

from .models import SellerAccount
from .services import (
    create_onboarding_link,
    get_or_create_seller_account,
    sync_seller_account,
    unready_items,
)

# Create the stripe instance
stripe.api_key = settings.STRIPE_SECRET_KEY
stripe.api_version = settings.STRIPE_API_VERSION

logger = logging.getLogger(__name__)


@login_required
def payment_process(request):
    order_id = request.session.get("order_id")
    order = get_object_or_404(Order, id=order_id)

    if request.method == "POST":
        products = [
            item.product
            for item in order.items.select_related("product", "product__created_by")
        ]

        # a listing may have been removed, or its seller suspended, since
        # the order was placed
        unavailable = unavailable_items(products)
        if unavailable:
            names = ", ".join(item.name for item in unavailable)
            return render(
                request,
                "payment/process.html",
                {
                    "order": order,
                    "payment_error": (
                        f"Some listings in this order are no longer available, "
                        f"so it can't be paid: {names}."
                    ),
                },
            )

        # sellers must still be able to receive their share
        blocked = unready_items(products)
        if blocked:
            names = ", ".join(item.name for item in blocked)
            return render(
                request,
                "payment/process.html",
                {
                    "order": order,
                    "payment_error": (
                        f"Some sellers aren't accepting payments yet, so this "
                        f"order can't be paid right now: {names}."
                    ),
                },
            )

        success_url = request.build_absolute_uri(reverse("payment:completed"))
        cancel_url = request.build_absolute_uri(reverse("payment:canceled"))

        # Stripe checkout session data
        session_data = {
            "mode": "payment",
            "client_reference_id": order.id,
            "success_url": success_url,
            "cancel_url": cancel_url,
            "line_items": [],
            # links the charge to the per-seller transfers made by the webhook
            "payment_intent_data": {"transfer_group": f"order_{order.id}"},
        }

        # add order items to Stripe checkout session
        for item in order.items.all():
            session_data["line_items"].append(
                {
                    "price_data": {
                        "unit_amount": int(item.price * Decimal(100)),
                        "currency": "usd",
                        "product_data": {
                            "name": item.product.name,
                        },
                    },
                    "quantity": item.quantity,
                }
            )

        # create Stripe checkout session
        session = stripe.checkout.Session.create(**session_data)

        # redirect to Stripe payment form
        return redirect(session.url, code=303)

    else:
        return render(request, "payment/process.html", locals())


def payment_completed(request):
    return render(request, "payment/completed.html")


def payment_canceled(request):
    return render(request, "payment/canceled.html")


@login_required
@require_POST
def connect_start(request):
    try:
        seller_account = get_or_create_seller_account(request.user)
        url = create_onboarding_link(request, seller_account)
    except stripe.StripeError as e:
        logger.error(f"Connect onboarding failed for user {request.user.id}: {e.code}")
        messages.error(
            request, "We couldn't reach Stripe just now. Please try again."
        )
        return redirect("dashboard:index")
    return HttpResponseRedirect(url, status=303)


@login_required
def connect_refresh(request):
    seller_account = SellerAccount.objects.filter(user=request.user).first()
    if seller_account is None:
        return redirect("dashboard:index")
    try:
        url = create_onboarding_link(request, seller_account)
    except stripe.StripeError as e:
        logger.error(f"Connect link refresh failed for user {request.user.id}: {e.code}")
        messages.error(
            request, "We couldn't reach Stripe just now. Please try again."
        )
        return redirect("dashboard:index")
    return redirect(url)


@login_required
def connect_return(request):
    seller_account = SellerAccount.objects.filter(user=request.user).first()
    if seller_account is None:
        return redirect("dashboard:index")
    try:
        account = stripe.Account.retrieve(seller_account.stripe_account_id)
    except stripe.StripeError as e:
        logger.error(f"Connect status sync failed for user {request.user.id}: {e.code}")
        messages.error(
            request,
            "We couldn't check your Stripe setup just now. Please refresh in a bit.",
        )
        return redirect("dashboard:index")

    sync_seller_account(seller_account, account)
    if seller_account.transfers_active:
        messages.success(request, "You're all set - payouts are active.")
    else:
        messages.info(
            request,
            "Your Stripe setup is still pending. Finish any remaining steps, "
            "or check back once Stripe has reviewed your details.",
        )
    return redirect("dashboard:index")


@login_required
@require_POST
def connect_dashboard(request):
    seller_account = SellerAccount.objects.filter(
        user=request.user, transfers_active=True
    ).first()
    if seller_account is None:
        return redirect("dashboard:index")
    try:
        login_link = stripe.Account.create_login_link(
            seller_account.stripe_account_id
        )
    except stripe.StripeError as e:
        logger.error(f"Express dashboard link failed for user {request.user.id}: {e.code}")
        messages.error(
            request, "We couldn't open your Stripe dashboard just now. Please try again."
        )
        return redirect("dashboard:index")
    return HttpResponseRedirect(login_link.url, status=303)
