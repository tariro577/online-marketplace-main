from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q

from item.models import Item


class ListingReport(models.Model):
    OPEN = "open"
    DISMISSED = "dismissed"
    ACTIONED = "actioned"
    STATUS_CHOICES = [
        (OPEN, "Open"),
        (DISMISSED, "Dismissed"),
        (ACTIONED, "Actioned"),
    ]

    item = models.ForeignKey(Item, related_name="reports", on_delete=models.CASCADE)
    reporter = models.ForeignKey(
        User, related_name="listing_reports", on_delete=models.CASCADE
    )
    reason = models.TextField(max_length=1000)
    # Only moderation.services changes this, and never back to open.
    status = models.CharField(
        max_length=10, choices=STATUS_CHOICES, default=OPEN, db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User, related_name="+", null=True, blank=True, on_delete=models.SET_NULL
    )

    class Meta:
        ordering = ("-created_at",)
        constraints = [
            # One open report per user and listing; a dismissed or actioned
            # report doesn't block a new one.
            models.UniqueConstraint(
                fields=["item", "reporter"],
                condition=Q(status="open"),
                name="unique_open_report_per_user_item",
            ),
        ]

    def __str__(self) -> str:
        return f"Report on {self.item} by {self.reporter}"
