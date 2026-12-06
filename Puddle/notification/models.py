from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q


class Notification(models.Model):
    class Kind(models.TextChoices):
        MESSAGE = "message", "Message"
        ORDER_PAID = "order_paid", "Order paid"
        ITEM_SOLD = "item_sold", "Item sold"

    recipient = models.ForeignKey(
        User, related_name="notifications", on_delete=models.CASCADE
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    actor = models.ForeignKey(
        User, related_name="+", on_delete=models.SET_NULL, null=True, blank=True
    )
    conversation = models.ForeignKey(
        "conversation.Conversation",
        related_name="notifications",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    order = models.ForeignKey(
        "orders.Order",
        related_name="notifications",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        indexes = [models.Index(fields=["recipient", "is_read"])]
        constraints = [
            # One unread message notice per conversation per recipient.
            models.UniqueConstraint(
                fields=["recipient", "conversation"],
                condition=Q(kind="message", is_read=False),
                name="unique_unread_message_notification",
            ),
            # Backstop for concurrent Stripe webhook redeliveries.
            models.UniqueConstraint(
                fields=["recipient", "order", "kind"],
                condition=Q(order__isnull=False),
                name="unique_order_notification",
            ),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} for {self.recipient.username}"
