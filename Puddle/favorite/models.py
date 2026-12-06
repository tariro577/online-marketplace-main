from django.contrib.auth.models import User
from django.db import models

from item.models import Item


class Favorite(models.Model):
    user = models.ForeignKey(User, related_name="favorites", on_delete=models.CASCADE)
    item = models.ForeignKey(Item, related_name="favorited_by", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "item")
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.user.username} saved {self.item.name}"
