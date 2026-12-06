from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from item.models import Item

from .models import ListingReport
from .services import (
    dismiss_reports,
    invalidate_listing_caches,
    reinstate_users,
    remove_listings,
    suspend_users,
)


def _plural(count, noun):
    return f"{count} {noun}{'s' if count != 1 else ''}"


@admin.register(ListingReport)
class ListingReportAdmin(admin.ModelAdmin):
    list_display = ["item", "reporter", "status", "created_at", "resolved_by"]
    list_filter = ["status"]
    search_fields = ["item__name", "reporter__username"]
    list_select_related = ["item", "reporter", "resolved_by"]
    # reports are evidence: status only changes through the actions below
    readonly_fields = [
        "item",
        "reporter",
        "reason",
        "status",
        "created_at",
        "resolved_at",
        "resolved_by",
    ]
    actions = ["remove_reported_listings", "dismiss_selected"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Remove reported listings", permissions=["change"])
    def remove_reported_listings(self, request, queryset):
        candidates = list(
            Item.objects.filter(reports__in=queryset, is_removed=False).distinct()
        )
        count = remove_listings(candidates, request.user)
        for item in candidates:
            self.log_change(request, item, "Removed by moderators from a report.")
        self.message_user(request, f"Removed {_plural(count, 'listing')}.")

    @admin.action(description="Dismiss selected reports", permissions=["change"])
    def dismiss_selected(self, request, queryset):
        candidates = list(queryset.filter(status=ListingReport.OPEN))
        count = dismiss_reports(candidates, request.user)
        for report in candidates:
            self.log_change(request, report, "Dismissed by moderators.")
        self.message_user(request, f"Dismissed {_plural(count, 'report')}.")


admin.site.unregister(User)


@admin.register(User)
class ModerationUserAdmin(UserAdmin):
    actions = ["suspend_selected", "reinstate_selected"]

    @admin.action(description="Suspend selected users", permissions=["change"])
    def suspend_selected(self, request, queryset):
        users = list(queryset)
        count, skipped = suspend_users(users, request.user)
        skipped_ids = {user.pk for user in skipped}
        for user in users:
            if user.is_active and user.pk not in skipped_ids:
                self.log_change(request, user, "Suspended by moderators.")
        self.message_user(request, f"Suspended {_plural(count, 'user')}.")
        if skipped:
            names = ", ".join(user.username for user in skipped)
            self.message_user(
                request,
                f"Superusers and your own account can't be suspended, so these "
                f"were left active: {names}.",
                messages.WARNING,
            )

    @admin.action(description="Reinstate selected users", permissions=["change"])
    def reinstate_selected(self, request, queryset):
        users = list(queryset)
        count = reinstate_users(users, request.user)
        for user in users:
            if not user.is_active:
                self.log_change(request, user, "Reinstated by moderators.")
        self.message_user(request, f"Reinstated {_plural(count, 'user')}.")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        # editing the checkbox directly hides or shows listings like the actions
        if "is_active" in form.changed_data:
            invalidate_listing_caches([obj.pk])
