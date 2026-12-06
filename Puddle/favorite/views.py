from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from item.models import Item

from .models import Favorite


@login_required
@require_POST
def toggle(request, item_pk):
    item = get_object_or_404(Item.objects.visible(), pk=item_pk)

    if item.created_by_id == request.user.id:
        raise Http404

    favorite, created = Favorite.objects.get_or_create(user=request.user, item=item)
    if created:
        messages.success(request, "Saved.")
    else:
        favorite.delete()
        messages.info(request, "Removed from saved items.")

    # The saved list posts `next` so removing keeps the user there; only
    # same-host targets are honored so the form can't be used to bounce
    # users off-site.
    next_url = request.POST.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect("item:detail", pk=item.id)


@login_required
def saved_list(request):
    favorites = request.user.favorites.filter(
        item__is_removed=False, item__created_by__is_active=True
    ).select_related("item", "item__created_by", "item__category")
    return render(request, "favorite/list.html", {"favorites": favorites})
