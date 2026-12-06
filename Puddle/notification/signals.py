import logging

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from conversation.models import ConversationMessage

from .services import notify_new_message

logger = logging.getLogger(__name__)


@receiver(post_save, sender=ConversationMessage)
def message_created(sender, instance, created, **kwargs):
    if not created:
        return
    # A notification failure must never block the chat message itself. The
    # savepoint keeps a failed query from breaking an enclosing transaction.
    try:
        with transaction.atomic():
            notify_new_message(instance)
    except Exception:
        logger.exception(f"Failed to notify for message: {instance.id}")
