from django.views.decorators.csrf import csrf_exempt
from django.core.cache import cache
from django.http import HttpResponse
from django.conf import settings
import stripe
import logging

from orders.models import Order
from item.models import Item

from .models import SellerAccount
from .services import create_order_payouts, sync_seller_account

logger = logging.getLogger(__name__)


@csrf_exempt
def stripe_webhook(request):
    payload = request.body
    sig_header = request.META["HTTP_STRIPE_SIGNATURE"]

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except ValueError as e:
        # Invalid payload
        logger.error(f"Invalid payload: {e}")
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError as e:
        # Invalid signature
        logger.error(f"Invalid signature: {e}")
        return HttpResponse(status=400)

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        if session["mode"] == "payment" and session["payment_status"] == "paid":
            try:
                order = Order.objects.get(id=session["client_reference_id"])
                logger.info(f"Order found: {order.id}")
            except Order.DoesNotExist:
                logger.error(f"Order not found: {session['client_reference_id']}")
                return HttpResponse(status=404)

            # snapshot before mutation so notices fire only on unpaid -> paid
            was_paid = order.paid

            # mark the order as paid
            order.paid = True
            order.save()
            logger.info(f"Order marked as paid: {order.id}")

            # store Stripe payment ID
            order.stripe_id = session.payment_intent
            order.save()

            # mark the items as sold
            for order_item in order.items.all():
                try:
                    item = Item.objects.get(id=order_item.product.id)
                    logger.info(f"Item found: {item.id}")
                except Item.DoesNotExist:
                    logger.error(f"Item not found: {order_item.product.id}")
                    return HttpResponse(status=404)

                item.is_sold = True
                item.save()
                logger.info(f"Item marked as sold: {item.id}")

                # Invalidate cache for items list
                cache_key = f"all_items_{item.category_id}_{item.created_by.id}"
                cache.delete(cache_key)
                logger.info(f"Cache invalidated for key: {cache_key}")

                # Invalidate cache for related items
                related_items_key = f"item_{item.id}_related_items"
                cache.delete(related_items_key)
                logger.info(
                    f"Cache invalidated for related items key: {related_items_key}"
                )

            # Payment state is already committed and is the source of truth,
            # so a notification failure must not fail the webhook.
            if not was_paid:
                from notification.services import notify_order_paid

                try:
                    notify_order_paid(order)
                except Exception:
                    logger.exception(f"Failed to notify for paid order: {order.id}")

            # Runs on every paid delivery, not only unpaid -> paid, so a
            # redelivery retries failed payouts. Paid and sold state above is
            # already committed and is never rolled back by a payout failure;
            # a 500 just asks Stripe to redeliver the event.
            if not create_order_payouts(order):
                logger.error(f"Payouts incomplete for order {order.id}, event {event.id}")
                return HttpResponse(status=500)

    return HttpResponse(status=200)


@csrf_exempt
def stripe_connect_webhook(request):
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE")
    if not sig_header:
        logger.error("Connect webhook missing signature header")
        return HttpResponse(status=400)

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_CONNECT_WEBHOOK_SECRET
        )
    except ValueError:
        logger.error("Connect webhook invalid payload")
        return HttpResponse(status=400)
    except stripe.error.SignatureVerificationError:
        logger.error("Connect webhook invalid signature")
        return HttpResponse(status=400)

    if event["type"] == "account.updated":
        account_id = event["data"]["object"]["id"]
        seller_account = SellerAccount.objects.filter(
            stripe_account_id=account_id
        ).first()
        if seller_account is None:
            logger.warning(
                f"Connect webhook for unknown account {account_id}, event {event.id}"
            )
            return HttpResponse(status=200)

        # Events can arrive late or out of order, so the event is only a
        # trigger: the purchase gate is synced from the account as it is now.
        try:
            account = stripe.Account.retrieve(account_id)
        except stripe.StripeError as e:
            logger.error(
                f"Connect account fetch failed: {account_id}, event {event.id}, "
                f"code {e.code}"
            )
            return HttpResponse(status=500)

        sync_seller_account(seller_account, account)
        logger.info(f"Connect account synced: {account_id}, event {event.id}")

    return HttpResponse(status=200)
