from decimal import Decimal
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from item.models import Category, Item
from payment.models import SellerAccount

from .models import Order, OrderItem

ADDRESS = {
    "first_name": "Ada",
    "last_name": "Lovelace",
    "email": "ada@example.com",
    "address": "12 Analytical Way",
    "postal_code": "10001",
    "city": "London",
}


class OrderCreateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.buyer = User.objects.create_user("buyer", password="pw")
        category = Category.objects.create(name="Home")
        cls.seller_a = User.objects.create_user("seller_a", password="pw")
        cls.seller_b = User.objects.create_user("seller_b", password="pw")
        SellerAccount.objects.create(
            user=cls.seller_a, stripe_account_id="acct_a", transfers_active=True
        )
        SellerAccount.objects.create(
            user=cls.seller_b, stripe_account_id="acct_b", transfers_active=True
        )
        cls.book = Item.objects.create(
            category=category, name="Book", price=12.5, created_by=cls.seller_a
        )
        cls.lamp = Item.objects.create(
            category=category, name="Lamp", price=40, created_by=cls.seller_b
        )

    def setUp(self):
        self.url = reverse("orders:order_create")
        delay_patcher = patch("orders.views.order_created.delay")
        self.delay = delay_patcher.start()
        self.addCleanup(delay_patcher.stop)

    def add_to_cart(self, item, quantity):
        response = self.client.post(
            reverse("cart:cart_add", args=[item.id]),
            {"quantity": quantity, "override": False},
        )
        self.assertRedirects(
            response, reverse("cart:cart_detail"), fetch_redirect_response=False
        )

    def session_cart(self):
        return self.client.session[settings.CART_SESSION_ID]

    def fill_cart(self):
        self.client.force_login(self.buyer)
        self.add_to_cart(self.book, 2)
        self.add_to_cart(self.lamp, 3)
        return self.session_cart()

    def messages(self, response):
        return [str(message) for message in get_messages(response.wsgi_request)]

    def test_anonymous_get_redirects_to_login(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(settings.LOGIN_URL))
        self.assertFalse(Order.objects.exists())

    def test_anonymous_post_redirects_to_login_and_creates_no_order(self):
        self.add_to_cart(self.book, 1)

        response = self.client.post(self.url, ADDRESS)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(settings.LOGIN_URL))
        self.assertFalse(Order.objects.exists())
        self.delay.assert_not_called()

    def test_valid_post_creates_order_from_cart(self):
        cart = self.fill_cart()
        cart_total = sum(
            Decimal(line["price"]) * line["quantity"] for line in cart.values()
        )
        self.assertEqual(cart_total, Decimal("145.00"))

        response = self.client.post(self.url, ADDRESS)

        order = Order.objects.get()
        self.assertEqual(order.user, self.buyer)
        for field, value in ADDRESS.items():
            self.assertEqual(getattr(order, field), value)
        self.assertFalse(order.paid)

        lines = {line.product: line for line in order.items.all()}
        self.assertEqual(set(lines), {self.book, self.lamp})
        self.assertEqual(lines[self.book].price, Decimal("12.50"))
        self.assertEqual(lines[self.book].quantity, 2)
        self.assertEqual(lines[self.lamp].price, Decimal("40.00"))
        self.assertEqual(lines[self.lamp].quantity, 3)
        self.assertEqual(order.get_total_cost(), cart_total)

        session = self.client.session
        self.assertNotIn(settings.CART_SESSION_ID, session)
        self.assertEqual(session["order_id"], order.id)
        self.assertRedirects(
            response, reverse("payment:process"), fetch_redirect_response=False
        )
        self.delay.assert_called_once_with(order.id)

    def test_invalid_post_shows_errors_and_keeps_cart(self):
        cart = self.fill_cart()
        data = {**ADDRESS}
        del data["first_name"]

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context["form"], "first_name", "This field is required."
        )
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.session_cart(), cart)
        self.delay.assert_not_called()

    def assert_unavailable_rejected(self, response, cart):
        self.assertRedirects(
            response, reverse("cart:cart_detail"), fetch_redirect_response=False
        )
        messages = self.messages(response)
        self.assertEqual(len(messages), 1)
        self.assertIn("no longer available", messages[0])
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.session_cart(), cart)
        self.delay.assert_not_called()

    def test_removed_listing_blocks_checkout(self):
        cart = self.fill_cart()
        Item.objects.filter(id=self.book.id).update(is_removed=True)

        response = self.client.post(self.url, ADDRESS)

        self.assert_unavailable_rejected(response, cart)

    def test_suspended_seller_blocks_checkout(self):
        cart = self.fill_cart()
        User.objects.filter(id=self.seller_b.id).update(is_active=False)

        response = self.client.post(self.url, ADDRESS)

        self.assert_unavailable_rejected(response, cart)

    def test_unready_seller_blocks_checkout(self):
        cart = self.fill_cart()
        SellerAccount.objects.filter(user=self.seller_a).update(transfers_active=False)

        response = self.client.post(self.url, ADDRESS)

        self.assertRedirects(
            response, reverse("cart:cart_detail"), fetch_redirect_response=False
        )
        messages = self.messages(response)
        self.assertEqual(len(messages), 1)
        self.assertIn("aren't accepting payments", messages[0])
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.session_cart(), cart)
        self.delay.assert_not_called()


class OrderHistoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.buyer = User.objects.create_user("buyer", password="pw")
        cls.other = User.objects.create_user("other", password="pw")
        seller = User.objects.create_user("seller", password="pw")
        category = Category.objects.create(name="Home")
        book = Item.objects.create(
            category=category, name="Book", price=12.5, created_by=seller
        )
        lamp = Item.objects.create(
            category=category, name="Lamp", price=40, created_by=seller
        )
        chair = Item.objects.create(
            category=category, name="Chair", price=75, created_by=seller
        )
        cls.paid_order = Order.objects.create(user=cls.buyer, paid=True, **ADDRESS)
        OrderItem.objects.create(
            order=cls.paid_order, product=book, price="12.50", quantity=2
        )
        cls.pending_order = Order.objects.create(user=cls.buyer, **ADDRESS)
        OrderItem.objects.create(
            order=cls.pending_order, product=lamp, price="40.00", quantity=1
        )
        cls.other_order = Order.objects.create(user=cls.other, **ADDRESS)
        OrderItem.objects.create(
            order=cls.other_order, product=chair, price="75.00", quantity=1
        )

    def setUp(self):
        self.url = reverse("orders:history")

    def test_user_without_orders_sees_empty_state(self):
        self.client.force_login(User.objects.create_user("newbie", password="pw"))

        response = self.client.get(self.url)

        self.assertContains(response, "No orders yet")
        self.assertContains(response, 'class="empty-state')
        self.assertContains(response, reverse("item:items"))

    def test_orders_show_status_badges_and_formatted_lines(self):
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(
            response, '<span class="badge badge-success">Paid</span>', count=1, html=True
        )
        self.assertContains(
            response,
            '<span class="badge badge-neutral">Pending</span>',
            count=1,
            html=True,
        )
        self.assertContains(response, f'id="order-{self.paid_order.id}-heading"')
        self.assertContains(response, f'id="order-{self.pending_order.id}-heading"')
        self.assertContains(response, "Book, 2 &times; $12.50")
        self.assertContains(response, "$25.00")
        self.assertContains(response, "Lamp, 1 &times; $40.00")

    def test_other_users_orders_never_appear(self):
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertNotContains(response, f'id="order-{self.other_order.id}-heading"')
        self.assertNotContains(response, "Chair")
        self.assertNotContains(response, "$75.00")
