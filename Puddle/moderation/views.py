from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from item.models import Item

from .forms import ListingReportForm
from .models import ListingReport

DUPLICATE_MESSAGE = "You've already reported this listing. Our moderators will review it."


@login_required
def report(request, item_pk):
    item = get_object_or_404(Item.objects.visible(), pk=item_pk)

    if item.created_by == request.user:
        raise Http404

    if ListingReport.objects.filter(
        item=item, reporter=request.user, status=ListingReport.OPEN
    ).exists():
        messages.info(request, DUPLICATE_MESSAGE)
        return redirect("item:detail", pk=item.id)

    if request.method == "POST":
        form = ListingReportForm(request.POST)
        if form.is_valid():
            listing_report = form.save(commit=False)
            listing_report.item = item
            listing_report.reporter = request.user
            try:
                with transaction.atomic():
                    listing_report.save()
            except IntegrityError:
                # a concurrent submit filed the same open report first
                messages.info(request, DUPLICATE_MESSAGE)
                return redirect("item:detail", pk=item.id)

            messages.success(request, "Thanks. Our moderators will review this listing.")
            return redirect("item:detail", pk=item.id)
    else:
        form = ListingReportForm()

    return render(
        request,
        "moderation/report.html",
        {
            "form": form,
            "item": item,
        },
    )
