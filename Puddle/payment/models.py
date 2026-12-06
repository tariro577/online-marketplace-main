from decimal import Decimal

from django.db import models
from django.conf import settings


class SellerAccount(models.Model):
    """A seller's Stripe Connect Express account and its synced status."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        related_name="seller_account",
        on_delete=models.CASCADE,
    )
    # the acct_... id - only ever set from a Stripe API response
    stripe_account_id = models.CharField(max_length=255, unique=True)
    # capabilities.transfers == "active"; this is the purchase gate
    transfers_active = models.BooleanField(default=False)
    # display only
    payouts_enabled = models.BooleanField(default=False)
    details_submitted = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} ({self.stripe_account_id})"


class SellerPayout(models.Model):
    """One seller's share of one paid order, transferred to their account."""

    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"
    STATUS_CHOICES = [
        (PENDING, "Pending"),
        (PAID, "Paid"),
        (FAILED, "Failed"),
    ]

    order = models.ForeignKey(
        "orders.Order",
        related_name="payouts",
        on_delete=models.CASCADE,
    )
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="payouts",
        on_delete=models.PROTECT,
    )
    # snapshot of the destination at transfer time
    stripe_account_id = models.CharField(max_length=255)
    # all amounts are USD cents; amount is the net (gross - fee)
    gross_amount = models.PositiveIntegerField()
    fee_amount = models.PositiveIntegerField()
    amount = models.PositiveIntegerField()
    currency = models.CharField(max_length=3, default="usd")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    stripe_transfer_id = models.CharField(max_length=255, blank=True)
    # Stripe's error code only - never the raw message or payload
    error_code = models.CharField(max_length=100, blank=True)
    # part of the transfer idempotency key; bumped after a definite failure
    # so a retry isn't answered with Stripe's cached error
    attempt = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["order", "seller"], name="unique_payout_per_order_seller"
            ),
        ]

    def __str__(self):
        return f"Payout {self.id} (order {self.order_id}, seller {self.seller_id})"

    @property
    def gross_dollars(self):
        return Decimal(self.gross_amount) / 100

    @property
    def fee_dollars(self):
        return Decimal(self.fee_amount) / 100

    @property
    def amount_dollars(self):
        return Decimal(self.amount) / 100
