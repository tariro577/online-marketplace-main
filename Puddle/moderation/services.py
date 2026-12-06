from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from item.models import Item
from item.views import _bump_items_cache_version

from .models import ListingReport


def unavailable_items(items):
    """Return the items buyers can no longer see, in input order."""
    return [item for item in items if not item.is_visible]


def invalidate_listing_caches(seller_ids):
    """Drop cached browse, related-items, and dashboard lists once committed.

    Deferred to commit so a concurrent request can't re-cache the old rows
    between the cache drop and the write landing.
    """
    seller_ids = set(seller_ids)

    def invalidate():
        _bump_items_cache_version()
        cache.delete_many([f"user_{seller_id}_all_items" for seller_id in seller_ids])

    transaction.on_commit(invalidate)


def remove_listings(items, staff_user):
    """Hide listings from buyers and resolve their open reports as actioned."""
    with transaction.atomic():
        changed = list(
            Item.objects.select_for_update().filter(
                pk__in=[item.pk for item in items], is_removed=False
            )
        )
        if not changed:
            return 0
        now = timezone.now()
        Item.objects.filter(pk__in=[item.pk for item in changed]).update(
            is_removed=True, removed_at=now
        )
        ListingReport.objects.filter(
            item__in=changed, status=ListingReport.OPEN
        ).update(
            status=ListingReport.ACTIONED, resolved_by=staff_user, resolved_at=now
        )
        invalidate_listing_caches(item.created_by_id for item in changed)
    return len(changed)


def restore_listings(items, staff_user):
    """Show removed listings again. Their reports stay resolved."""
    with transaction.atomic():
        changed = list(
            Item.objects.select_for_update().filter(
                pk__in=[item.pk for item in items], is_removed=True
            )
        )
        if not changed:
            return 0
        Item.objects.filter(pk__in=[item.pk for item in changed]).update(
            is_removed=False, removed_at=None
        )
        invalidate_listing_caches(item.created_by_id for item in changed)
    return len(changed)


def dismiss_reports(reports, staff_user):
    """Close open reports without acting on their listings."""
    with transaction.atomic():
        return ListingReport.objects.filter(
            pk__in=[report.pk for report in reports], status=ListingReport.OPEN
        ).update(
            status=ListingReport.DISMISSED,
            resolved_by=staff_user,
            resolved_at=timezone.now(),
        )


def suspend_users(users, staff_user):
    """Deactivate accounts, never a superuser or the acting staff user.

    Returns the number suspended and the users that were skipped.
    """
    users = list(users)
    skipped = [user for user in users if user.is_superuser or user.pk == staff_user.pk]
    skipped_ids = {user.pk for user in skipped}
    with transaction.atomic():
        targets = User.objects.filter(
            pk__in=[user.pk for user in users if user.pk not in skipped_ids],
            is_superuser=False,
            is_active=True,
        )
        target_ids = list(targets.values_list("pk", flat=True))
        changed = User.objects.filter(pk__in=target_ids).update(is_active=False)
        if changed:
            invalidate_listing_caches(target_ids)
    return changed, skipped


def reinstate_users(users, staff_user):
    """Reactivate suspended accounts."""
    with transaction.atomic():
        targets = User.objects.filter(
            pk__in=[user.pk for user in users], is_active=False
        )
        target_ids = list(targets.values_list("pk", flat=True))
        changed = User.objects.filter(pk__in=target_ids).update(is_active=True)
        if changed:
            invalidate_listing_caches(target_ids)
    return changed
