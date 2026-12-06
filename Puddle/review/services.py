from django.core.cache import cache
from django.db.models import Avg, Count

from .models import Review


def _rating_cache_key(seller_id):
    return f"seller_{seller_id}_rating_summary"


def seller_rating_summary(seller_id):
    """Average rating and review count for a seller, cached per seller.

    Shared by the item detail page and the seller's dashboard so both read
    the same cached value instead of each running their own aggregate query.
    """
    cache_key = _rating_cache_key(seller_id)
    summary = cache.get(cache_key)
    if summary is None:
        aggregate = Review.objects.filter(seller_id=seller_id).aggregate(
            avg=Avg("rating"), count=Count("id")
        )
        summary = {"avg": aggregate["avg"], "count": aggregate["count"]}
        cache.set(cache_key, summary, timeout=300)
    return summary


def invalidate_seller_rating(seller_id):
    cache.delete(_rating_cache_key(seller_id))
