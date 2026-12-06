from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Notification


@login_required
def notification_list(request):
    notifications = request.user.notifications.select_related(
        "actor", "conversation__item", "order"
    )
    has_unread = any(not notification.is_read for notification in notifications)
    return render(
        request,
        "notification/list.html",
        {"notifications": notifications, "has_unread": has_unread},
    )


@login_required
@require_POST
def open_notification(request, pk):
    notification = get_object_or_404(Notification, pk=pk, recipient=request.user)
    notification.is_read = True
    notification.save(update_fields=["is_read"])

    # Targets are derived from kind on the server, never from the client.
    if notification.kind == Notification.Kind.MESSAGE:
        return redirect("conversation:detail", pk=notification.conversation_id)
    if notification.kind == Notification.Kind.ORDER_PAID:
        return redirect("orders:history")
    return redirect("dashboard:sold_items")


@login_required
@require_POST
def mark_all_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    return redirect("notification:list")
