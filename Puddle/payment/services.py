from collections import defaultdict
from decimal import Decimal
import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.urls import reverse
import stripe

from .models import SellerAccount, SellerPayout

stripe.api_key = settings.STRIPE_SECRET_KEY
stripe.api_version = settings.STRIPE_API_VERSION

logger = logging.getLogger(__name__)


def get_or_create_seller_account(user):
    """Return the user's SellerAccount, creating the Express account if needed."""
    try:
        return user.seller_account
    except SellerAccount.DoesNotExist:
        pass

    # The idempotency key makes a double click (or a retry after a failed DB
    # write) return the same acct_ instead of creating a second account.
    account = stripe.Account.create(
        type="express",
        country="US",
        capabilities={"transfers": {"requested": True}},
        metadata={"user_id": str(user.id)},
        idempotency_key=f"connect-account-{user.id}",
    )
    try:
        seller_account = SellerAccount.objects.create(
            user=user, stripe_account_id=account.id
        )
    except IntegrityError:
        # a concurrent request stored the same account first
        seller_account = SellerAccount.objects.get(user=user)
    sync_seller_account(seller_account, account)
    logger.info(f"Connect account {account.id} linked to user {user.id}")
    return seller_account


def create_onboarding_link(request, seller_account):
    """Return the URL of a fresh, single-use Express onboarding link."""
    link = stripe.AccountLink.create(
        account=seller_account.stripe_account_id,
        refresh_url=request.build_absolute_uri(reverse("payment:connect_refresh")),
        return_url=request.build_absolute_uri(reverse("payment:connect_return")),
        type="account_onboarding",
    )
    return link.url


def sync_seller_account(seller_account, stripe_account):
    """Copy the Stripe account's status flags onto the local record."""
    capabilities = stripe_account.get("capabilities") or {}
    seller_account.transfers_active = capabilities.get("transfers") == "active"
    seller_account.payouts_enabled = bool(stripe_account.get("payouts_enabled"))
    seller_account.details_submitted = bool(stripe_account.get("details_submitted"))
    seller_account.save(
        update_fields=[
            "transfers_active",
            "payouts_enabled",
            "details_submitted",
            "updated",
        ]
    )


def can_accept_payments(user):
    """True only when the seller's connected account can receive transfers."""
    return SellerAccount.objects.filter(user=user, transfers_active=True).exists()


def unready_items(items):
    """Return the items whose seller cannot accept payments yet."""
    seller_ids = {item.created_by_id for item in items}
    ready = set(
        SellerAccount.objects.filter(
            user_id__in=seller_ids, transfers_active=True
        ).values_list("user_id", flat=True)
    )
    return [item for item in items if item.created_by_id not in ready]


def platform_fee(gross):
    """Platform fee in cents: PLATFORM_FEE_PERCENT of gross, rounded half-up."""
    return (gross * settings.PLATFORM_FEE_PERCENT + 50) // 100


def create_order_payouts(order):
    """Transfer each seller's share of a paid order to their connected account.

    Safe to call again for the same order. Each seller's amounts are frozen
    the first time the order is seen, a payout that is already paid is
    skipped, and a matching transfer Stripe already holds for the seller is
    adopted instead of creating a second one. Returns True only when every
    payout row for the order is paid.
    """
    _freeze_payout_amounts(order)
    stripe_state = _OrderStripeState(order)

    unpaid = order.payouts.exclude(status=SellerPayout.PAID)
    for payout_id in unpaid.values_list("id", flat=True):
        # Lock the row so a concurrent redelivery can't overwrite the
        # result of a transfer that is in flight.
        with transaction.atomic():
            payout = SellerPayout.objects.select_for_update().get(id=payout_id)
            if payout.status != SellerPayout.PAID:
                _pay_one(payout, stripe_state)

    return not order.payouts.exclude(status=SellerPayout.PAID).exists()


def _freeze_payout_amounts(order):
    """Create one payout row per seller with that seller's share of the order.

    Existing rows are left as they are, so a retry never pays a different
    amount even if order lines have since changed.
    """
    gross_by_seller = defaultdict(int)
    for order_item in order.items.select_related("product"):
        gross_by_seller[order_item.product.created_by_id] += (
            int(order_item.price * Decimal(100)) * order_item.quantity
        )

    for seller_id, gross in gross_by_seller.items():
        fee = platform_fee(gross)
        SellerPayout.objects.get_or_create(
            order=order,
            seller_id=seller_id,
            defaults={
                "gross_amount": gross,
                "fee_amount": fee,
                "amount": gross - fee,
            },
        )


class _OrderStripeState:
    """Stripe lookups for one order, fetched at most once per call."""

    def __init__(self, order):
        self.order = order
        self.transfer_group = f"order_{order.id}"
        self._transfers_by_seller = None
        self._charge_id = None

    def existing_transfer(self, seller_id):
        # unlike the 24-hour idempotency key, this guard never expires
        if self._transfers_by_seller is None:
            self._transfers_by_seller = {
                transfer.metadata.get("seller_id"): transfer
                for transfer in stripe.Transfer.list(
                    transfer_group=self.transfer_group, limit=100
                ).auto_paging_iter()
            }
        return self._transfers_by_seller.get(str(seller_id))

    def charge_id(self):
        if self._charge_id is None:
            self._charge_id = stripe.PaymentIntent.retrieve(
                self.order.stripe_id
            ).latest_charge
        return self._charge_id


def _pay_one(payout, stripe_state):
    """Pay one locked, unpaid payout row and save the outcome."""
    order_id = stripe_state.order.id
    if payout.amount == 0:
        _mark_paid(payout, "")
        return

    seller_account = SellerAccount.objects.filter(user_id=payout.seller_id).first()
    if seller_account is None:
        _mark_failed(payout, "no_connected_account")
        return
    payout.stripe_account_id = seller_account.stripe_account_id

    try:
        transfer = stripe_state.existing_transfer(payout.seller_id)
        if transfer is not None and not _transfer_matches(transfer, payout):
            # someone else's transfer under our ids - never pay over it
            _mark_failed(payout, "transfer_mismatch")
            return
        if transfer is None:
            transfer = stripe.Transfer.create(
                amount=payout.amount,
                currency="usd",
                destination=payout.stripe_account_id,
                transfer_group=stripe_state.transfer_group,
                source_transaction=stripe_state.charge_id(),
                metadata={
                    "order_id": str(order_id),
                    "seller_id": str(payout.seller_id),
                },
                idempotency_key=(
                    f"payout-order-{order_id}-seller-{payout.seller_id}"
                    f"-attempt-{payout.attempt}"
                ),
            )
    except (stripe.APIConnectionError, stripe.APIError):
        # Stripe may have created the transfer; the existing-transfer
        # lookup adopts it on the next delivery
        _mark_failed(payout, "unknown_outcome")
        return
    except stripe.StripeError as e:
        # Stripe replays a saved error for the same key for 24 hours, so a
        # definite failure moves the next retry onto a fresh key
        payout.attempt += 1
        _mark_failed(payout, (e.code or "stripe_error")[:100])
        return

    _mark_paid(payout, transfer.id)


def _transfer_matches(transfer, payout):
    """True when an existing transfer is exactly this payout's transfer."""
    return (
        transfer.get("destination") == payout.stripe_account_id
        and transfer.get("amount") == payout.amount
        and transfer.metadata.get("order_id") == str(payout.order_id)
    )


def _mark_paid(payout, transfer_id):
    payout.status = SellerPayout.PAID
    payout.stripe_transfer_id = transfer_id
    payout.error_code = ""
    payout.save()
    logger.info(
        f"Payout paid: order {payout.order_id}, seller {payout.seller_id}, "
        f"account {payout.stripe_account_id}, transfer {transfer_id}"
    )


def _mark_failed(payout, error_code):
    payout.status = SellerPayout.FAILED
    payout.error_code = error_code
    payout.save()
    logger.error(
        f"Payout failed: order {payout.order_id}, seller {payout.seller_id}, "
        f"account {payout.stripe_account_id}, code {error_code}"
    )
