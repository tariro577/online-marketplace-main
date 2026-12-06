from django.core.validators import MaxValueValidator, MinValueValidator
from django.contrib.auth.models import User
from django.db import models

from orders.models import Order


# Create your models here.
class Review(models.Model):
    order = models.ForeignKey(Order, related_name="reviews", on_delete=models.CASCADE)
    seller = models.ForeignKey(
        User, related_name="reviews_received", on_delete=models.CASCADE
    )
    reviewer = models.ForeignKey(
        User, related_name="reviews_written", on_delete=models.CASCADE
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # An order has exactly one buyer, so (order, seller) alone already
        # implies the reviewer and is enough to block a duplicate review.
        unique_together = ("order", "seller")
        ordering = ("-created_at",)

    def __str__(self):
        return f"Review {self.id} for {self.seller.username}"
