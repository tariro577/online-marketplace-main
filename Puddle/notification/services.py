from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Notification


def notify_new_message(message):
    conversation = message.conversation
    recipients = conversation.members.exclude(id=message.created_by_id)

    for recipient in recipients:
        if _bump_unread_message(recipient, conversation, message):
            continue
        try:
            with transaction.atomic():
                Notification.objects.create(
                    recipient=recipient,
                    kind=Notification.Kind.MESSAGE,
                    actor=message.created_by,
                    conversation=conversation,
                )
        except IntegrityError:
            # A concurrent message created the unread notice first.
            _bump_unread_message(recipient, conversation, message)


def _bump_unread_message(recipient, conversation, message):
    # .update() bypasses auto_now, so updated_at is set explicitly.
    return Notification.objects.filter(
        recipient=recipient,
        kind=Notification.Kind.MESSAGE,
        conversation=conversation,
        is_read=False,
    ).update(actor=message.created_by, updated_at=timezone.now())


def notify_order_paid(order):
    if order.user_id:
        _get_or_create_order_notice(order.user_id, Notification.Kind.ORDER_PAID, order)

    seller_ids = (
        order.items.exclude(product__created_by_id=order.user_id)
        .values_list("product__created_by_id", flat=True)
        .distinct()
    )
    for seller_id in seller_ids:
        _get_or_create_order_notice(seller_id, Notification.Kind.ITEM_SOLD, order)


def _get_or_create_order_notice(recipient_id, kind, order):
    try:
        with transaction.atomic():
            Notification.objects.get_or_create(
                recipient_id=recipient_id, kind=kind, order=order
            )
    except IntegrityError:
        # A concurrent webhook redelivery created it first.
        pass


def mark_conversation_read(user, conversation):
    Notification.objects.filter(
        recipient=user,
        kind=Notification.Kind.MESSAGE,
        conversation=conversation,
        is_read=False,
    ).update(is_read=True)
