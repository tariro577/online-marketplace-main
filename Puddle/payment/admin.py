from django.contrib import admin

from .models import SellerAccount, SellerPayout


@admin.register(SellerAccount)
class SellerAccountAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "stripe_account_id",
        "transfers_active",
        "payouts_enabled",
        "details_submitted",
        "updated",
    ]
    list_filter = ["transfers_active", "payouts_enabled", "details_submitted"]
    search_fields = ["user__username", "stripe_account_id"]


@admin.register(SellerPayout)
class SellerPayoutAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "order",
        "seller",
        "gross_amount",
        "fee_amount",
        "amount",
        "status",
        "stripe_transfer_id",
        "error_code",
        "updated",
    ]
    list_filter = ["status"]
    search_fields = ["order__id", "seller__username", "stripe_transfer_id"]
    # money records: only the status can be changed by hand
    readonly_fields = [
        "order",
        "seller",
        "stripe_account_id",
        "gross_amount",
        "fee_amount",
        "amount",
        "currency",
        "stripe_transfer_id",
        "error_code",
        "attempt",
        "created",
        "updated",
    ]

    def has_add_permission(self, request):
        return False
