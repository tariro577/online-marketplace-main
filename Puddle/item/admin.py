from django.contrib import admin

from moderation.services import remove_listings, restore_listings

from .models import Category, Item

# Register your models here.
admin.site.register(Category)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "created_by",
        "category",
        "price",
        "is_sold",
        "is_removed",
        "created_at",
    ]
    list_filter = ["is_removed", "is_sold"]
    search_fields = ["name", "created_by__username"]
    # moderation state only changes through the actions below
    readonly_fields = ["is_removed", "removed_at"]
    actions = ["remove_selected", "restore_selected"]

    @admin.action(description="Remove selected listings", permissions=["change"])
    def remove_selected(self, request, queryset):
        candidates = list(queryset.filter(is_removed=False))
        count = remove_listings(candidates, request.user)
        for item in candidates:
            self.log_change(request, item, "Removed by moderators.")
        self.message_user(request, f"Removed {count} listing{'s' if count != 1 else ''}.")

    @admin.action(description="Restore selected listings", permissions=["change"])
    def restore_selected(self, request, queryset):
        candidates = list(queryset.filter(is_removed=True))
        count = restore_listings(candidates, request.user)
        for item in candidates:
            self.log_change(request, item, "Restored by moderators.")
        self.message_user(request, f"Restored {count} listing{'s' if count != 1 else ''}.")
