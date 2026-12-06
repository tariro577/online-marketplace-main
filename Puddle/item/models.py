from django.db import models
from django.contrib.auth.models import User
from django.templatetags.static import static


# Create your models here.
class Category(models.Model):
    name = models.CharField(max_length=255)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class ItemQuerySet(models.QuerySet):
    def visible(self):
        """Listings buyers may see: not removed by moderators, seller active."""
        return self.filter(is_removed=False, created_by__is_active=True)


class Item(models.Model):
    category = models.ForeignKey(
        Category, related_name="items", on_delete=models.CASCADE
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    price = models.FloatField()
    image = models.ImageField(upload_to="items_images", blank=True, null=True)
    is_sold = models.BooleanField(default=False)
    created_by = models.ForeignKey(User, related_name="items", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    # Only moderation.services changes these.
    is_removed = models.BooleanField(default=False, db_index=True)
    removed_at = models.DateTimeField(null=True, blank=True)

    objects = ItemQuerySet.as_manager()

    def __str__(self) -> str:
        return self.name

    @property
    def is_visible(self) -> bool:
        """Same rule as `ItemQuerySet.visible`, for one loaded instance."""
        return not self.is_removed and self.created_by.is_active

    @property
    def image_url(self) -> str:
        """The listing photo, or the Passage mark when the item has none."""
        if self.image:
            return self.image.url
        return static("brand/passage-mark-mono.svg")
