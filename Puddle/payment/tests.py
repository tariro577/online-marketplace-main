import hashlib
import hmac
import json
import time
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from item.models import Category, Item
from notification.models import Notification
from orders.models import Order, OrderItem

from .models import SellerAccount


def signed_payload(body, secret=None):
    """Return the payload bytes and a Stripe v1 signature header for them."""
    payload = body if isinstance(body, str) else json.dumps(body)
    secret = secret or settings.STRIPE_WEBHOOK_SECRET
    timestamp = int(time.time())
    signature = hmac.new(
        secret.encode(), f"{timestamp}.{payload}".encode(), hashlib.sha256
    ).hexdigest()
    return payload.encode(), f"t={timestamp},v1={signature}"


def checkout_event(order_id, payment_status="paid", event_type=None):
    return {
        "id": "evt_test_checkout",
        "object": "event",
        "type": event_type or "checkout.session.completed",
        "data": {
            "object": {
                "object": "checkout.session",
                "mode": "payment",
                "payment_status": payment_status,
                "client_reference_id": str(order_id),
                "payment_intent": "pi_test_paid",
            }
        },
    }


class StripeWebhookTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.buyer = User.objects.create_user("buyer", password="pw")
        cls.seller_a = User.objects.create_user("seller_a", password="pw")
        cls.seller_b = User.objects.create_user("seller_b", password="pw")
        category = Category.objects.create(name="Home")
        cls.book = Item.objects.create(
            category=category, name="Book", price=12.5, created_by=cls.seller_a
        )
        cls.lamp = Item.objects.create(
            category=category, name="Lamp", price=40, created_by=cls.seller_b
        )
        cls.unrelated = Item.objects.create(
            category=category, name="Chair", price=75, created_by=cls.seller_a
        )
        cls.order = Order.objects.create(
            user=cls.buyer,
            first_name="Ada",
            last_name="Lovelace",
            email="ada@example.com",
            address="12 Analytical Way",
            postal_code="10001",
            city="London",
        )
        OrderItem.objects.create(
            order=cls.order, product=cls.book, price="12.50", quantity=2
        )
        OrderItem.objects.create(
            order=cls.order, product=cls.lamp, price="40.00", quantity=1
        )

    def setUp(self):
        self.url = reverse("payment:stripe-webhook")
        payouts_patcher = patch(
            "payment.webhooks.create_order_payouts", return_value=True
        )
        self.create_order_payouts = payouts_patcher.start()
        self.addCleanup(payouts_patcher.stop)

    def post_event(self, body, secret=None):
        payload, signature = signed_payload(body, secret)
        return self.client.post(
            self.url,
            payload,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=signature,
        )

    def assert_paid_and_sold(self):
        self.order.refresh_from_db()
        self.assertTrue(self.order.paid)
        self.assertEqual(self.order.stripe_id, "pi_test_paid")
        for item in (self.book, self.lamp):
            item.refresh_from_db()
            self.assertTrue(item.is_sold)

    def assert_nothing_changed(self):
        self.order.refresh_from_db()
        self.assertFalse(self.order.paid)
        self.assertEqual(self.order.stripe_id, "")
        self.assertFalse(Item.objects.filter(is_sold=True).exists())
        self.assertFalse(Notification.objects.exists())

    def test_paid_session_marks_order_paid_and_items_sold(self):
        response = self.post_event(checkout_event(self.order.id))

        self.assertEqual(response.status_code, 200)
        self.assert_paid_and_sold()
        self.unrelated.refresh_from_db()
        self.assertFalse(self.unrelated.is_sold)

        notices = Notification.objects.filter(order=self.order)
        self.assertEqual(notices.count(), 3)
        self.assertEqual(
            notices.filter(
                recipient=self.buyer, kind=Notification.Kind.ORDER_PAID
            ).count(),
            1,
        )
        for seller in (self.seller_a, self.seller_b):
            self.assertEqual(
                notices.filter(
                    recipient=seller, kind=Notification.Kind.ITEM_SOLD
                ).count(),
                1,
            )
        self.create_order_payouts.assert_called_once_with(self.order)

    def test_redelivery_keeps_state_and_retries_payouts(self):
        self.post_event(checkout_event(self.order.id))
        notice_count = Notification.objects.count()

        response = self.post_event(checkout_event(self.order.id))

        self.assertEqual(response.status_code, 200)
        self.assert_paid_and_sold()
        self.assertEqual(Notification.objects.count(), notice_count)
        self.assertEqual(self.create_order_payouts.call_count, 2)
        self.create_order_payouts.assert_called_with(self.order)

    def test_incomplete_payouts_return_500_without_rollback(self):
        self.create_order_payouts.return_value = False

        with self.assertLogs("payment.webhooks", level="ERROR"):
            response = self.post_event(checkout_event(self.order.id))

        self.assertEqual(response.status_code, 500)
        self.assert_paid_and_sold()

    def test_notification_failure_still_returns_200(self):
        with patch(
            "notification.services.notify_order_paid", side_effect=Exception("boom")
        ), self.assertLogs("payment.webhooks", level="ERROR"):
            response = self.post_event(checkout_event(self.order.id))

        self.assertEqual(response.status_code, 200)
        self.assert_paid_and_sold()

    def test_unknown_order_returns_404(self):
        with self.assertLogs("payment.webhooks", level="ERROR"):
            response = self.post_event(checkout_event(self.order.id + 1000))

        self.assertEqual(response.status_code, 404)
        self.assert_nothing_changed()
        self.create_order_payouts.assert_not_called()

    def test_unpaid_session_changes_nothing(self):
        response = self.post_event(
            checkout_event(self.order.id, payment_status="unpaid")
        )

        self.assertEqual(response.status_code, 200)
        self.assert_nothing_changed()
        self.create_order_payouts.assert_not_called()

    def test_other_event_type_changes_nothing(self):
        response = self.post_event(
            checkout_event(self.order.id, event_type="payment_intent.succeeded")
        )

        self.assertEqual(response.status_code, 200)
        self.assert_nothing_changed()
        self.create_order_payouts.assert_not_called()

    def test_wrong_signature_returns_400(self):
        with self.assertLogs("payment.webhooks", level="ERROR"):
            response = self.post_event(
                checkout_event(self.order.id), secret="whsec_other"
            )

        self.assertEqual(response.status_code, 400)
        self.assert_nothing_changed()
        self.create_order_payouts.assert_not_called()

    def test_invalid_json_returns_400(self):
        with self.assertLogs("payment.webhooks", level="ERROR"):
            response = self.post_event("not json")

        self.assertEqual(response.status_code, 400)
        self.assert_nothing_changed()
        self.create_order_payouts.assert_not_called()


class PaymentPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.buyer = User.objects.create_user("buyer", password="pw")
        seller = User.objects.create_user("seller", password="pw")
        SellerAccount.objects.create(
            user=seller, stripe_account_id="acct_seller", transfers_active=True
        )
        category = Category.objects.create(name="Home")
        cls.book = Item.objects.create(
            category=category, name="Book", price=12.5, created_by=seller
        )
        cls.lamp = Item.objects.create(
            category=category, name="Lamp", price=40, created_by=seller
        )
        cls.order = Order.objects.create(
            user=cls.buyer,
            first_name="Ada",
            last_name="Lovelace",
            email="ada@example.com",
            address="12 Analytical Way",
            postal_code="10001",
            city="London",
        )
        OrderItem.objects.create(
            order=cls.order, product=cls.book, price="12.50", quantity=2
        )
        OrderItem.objects.create(
            order=cls.order, product=cls.lamp, price="40.00", quantity=1
        )

    def setUp(self):
        self.client.force_login(self.buyer)
        session = self.client.session
        session["order_id"] = self.order.id
        session.save()

    def test_process_get_renders_lines_and_total(self):
        response = self.client.get(reverse("payment:process"))

        self.assertContains(response, f"Order #{self.order.id}")
        self.assertContains(response, "Book")
        self.assertContains(response, "2 &times; $12.50")
        self.assertContains(response, "$25.00")
        self.assertContains(response, "1 &times; $40.00")
        self.assertContains(response, "$65.00")
        self.assertContains(response, "Pay now")
        self.assertNotContains(response, 'role="alert"')

    def test_process_post_with_removed_listing_shows_alert_without_stripe(self):
        Item.objects.filter(id=self.book.id).update(is_removed=True)

        with patch("stripe.checkout.Session.create") as create_session:
            response = self.client.post(reverse("payment:process"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'role="alert"')
        self.assertContains(response, "no longer available")
        self.assertContains(response, "$65.00")
        create_session.assert_not_called()

    def test_completed_explains_webhook_lag_and_links_orders(self):
        response = self.client.get(reverse("payment:completed"))

        self.assertContains(response, "Thanks, your payment went through.")
        self.assertContains(response, "show as Paid in My orders")
        self.assertContains(response, reverse("orders:history"))
        self.assertContains(response, reverse("item:items"))

    def test_canceled_with_order_offers_return_to_payment(self):
        response = self.client.get(reverse("payment:canceled"))

        self.assertContains(response, "No payment was taken")
        self.assertNotContains(response, "problem processing your payment")
        self.assertContains(response, "Return to payment")
        self.assertContains(response, reverse("payment:process"))

    def test_canceled_without_order_hides_return_to_payment(self):
        self.client.logout()

        response = self.client.get(reverse("payment:canceled"))

        self.assertContains(response, "No payment was taken")
        self.assertNotContains(response, "Return to payment")
        self.assertContains(response, reverse("item:items"))
