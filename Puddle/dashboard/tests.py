from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from item.models import Category, Item
from orders.models import Order, OrderItem
from payment.models import SellerAccount, SellerPayout
from review.models import Review

ADDRESS = {
    "first_name": "Ada",
    "last_name": "Lovelace",
    "email": "ada@example.com",
    "address": "12 Analytical Way",
    "postal_code": "10001",
    "city": "London",
}


class DashboardIndexTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = User.objects.create_user("seller", password="pw")
        cls.buyer = User.objects.create_user("buyer", password="pw")
        cls.category = Category.objects.create(name="Home")

    def setUp(self):
        # the view caches each seller's items, so start every test cold
        cache.clear()
        self.url = reverse("dashboard:index")
        self.client.force_login(self.seller)

    def test_not_connected_seller_is_asked_to_connect(self):
        response = self.client.get(self.url)

        self.assertContains(response, "Not connected")
        self.assertContains(response, "Connect Stripe to get paid")
        self.assertContains(response, reverse("payment:connect_start"))
        self.assertNotContains(response, reverse("payment:connect_dashboard"))

    def test_unfinished_setup_offers_to_finish(self):
        SellerAccount.objects.create(user=self.seller, stripe_account_id="acct_s")

        response = self.client.get(self.url)

        self.assertContains(response, "Setup unfinished")
        self.assertContains(response, "Finish Stripe setup")
        self.assertContains(response, reverse("payment:connect_start"))

    def test_active_payouts_open_stripe_dashboard(self):
        SellerAccount.objects.create(
            user=self.seller, stripe_account_id="acct_s", transfers_active=True
        )

        response = self.client.get(self.url)

        self.assertContains(response, "Payouts active")
        self.assertContains(response, "Open Stripe dashboard")
        self.assertContains(response, reverse("payment:connect_dashboard"))
        self.assertNotContains(response, "Connect Stripe to get paid")

    def test_new_seller_sees_empty_listings_and_actions(self):
        response = self.client.get(self.url)

        self.assertContains(response, "No listings yet")
        self.assertContains(response, reverse("item:new"))
        self.assertContains(response, reverse("dashboard:sold_items"))

    def test_removed_listing_shows_moderation_badge(self):
        Item.objects.create(
            category=self.category, name="Lamp", price=40, created_by=self.seller
        )
        Item.objects.create(
            category=self.category,
            name="Banned poster",
            price=5,
            created_by=self.seller,
            is_removed=True,
        )

        response = self.client.get(self.url)

        self.assertNotContains(response, "No listings yet")
        self.assertContains(response, "Lamp")
        self.assertContains(response, "Banned poster")
        self.assertContains(response, "$40.00")
        self.assertContains(response, "Removed by moderators", count=1)

    def test_no_reviews_shows_empty_state(self):
        response = self.client.get(self.url)

        self.assertContains(response, "No reviews yet")

    def test_existing_review_is_listed_with_rating(self):
        order = Order.objects.create(user=self.buyer, paid=True, **ADDRESS)
        Review.objects.create(
            order=order,
            seller=self.seller,
            reviewer=self.buyer,
            rating=4,
            comment="Lovely lamp, fast handover.",
        )

        response = self.client.get(self.url)

        self.assertNotContains(response, "No reviews yet")
        self.assertContains(response, "4.0 out of 5 (1 review)")
        self.assertContains(response, "Rated 4 out of 5")
        self.assertContains(response, "by buyer")
        self.assertContains(response, "Lovely lamp, fast handover.")


class SoldItemsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        buyer = User.objects.create_user("buyer", password="pw")
        cls.seller_a = User.objects.create_user("seller_a", password="pw")
        cls.seller_b = User.objects.create_user("seller_b", password="pw")
        cls.category = Category.objects.create(name="Home")
        book = Item.objects.create(
            category=cls.category, name="Book", price=12.5, created_by=cls.seller_a
        )
        lamp = Item.objects.create(
            category=cls.category, name="Lamp", price=40, created_by=cls.seller_b
        )
        cls.order = Order.objects.create(user=buyer, paid=True, **ADDRESS)
        OrderItem.objects.create(
            order=cls.order, product=book, price="12.50", quantity=2
        )
        OrderItem.objects.create(
            order=cls.order, product=lamp, price="40.00", quantity=1
        )
        SellerPayout.objects.create(
            order=cls.order,
            seller=cls.seller_a,
            stripe_account_id="acct_a",
            gross_amount=2500,
            fee_amount=250,
            amount=2250,
            status=SellerPayout.PAID,
        )
        SellerPayout.objects.create(
            order=cls.order,
            seller=cls.seller_b,
            stripe_account_id="acct_b",
            gross_amount=4000,
            fee_amount=400,
            amount=3600,
            status=SellerPayout.FAILED,
        )
        cls.buyer = buyer

    def setUp(self):
        self.url = reverse("dashboard:sold_items")

    def test_paid_order_shows_payout_breakdown_and_status(self):
        self.client.force_login(self.seller_a)

        response = self.client.get(self.url)

        self.assertContains(response, f"Order #{self.order.id}")
        self.assertContains(response, "Book, 2 &times; $12.50")
        self.assertContains(response, "Platform fee (10%)")
        self.assertContains(response, "$25.00")
        self.assertContains(response, "&minus;$2.50")
        self.assertContains(response, "$22.50")
        self.assertContains(
            response,
            '<span class="badge badge-success">Paid out</span>',
            html=True,
        )
        self.assertContains(response, reverse("dashboard:index"))

    def test_order_without_payout_says_no_payout_yet(self):
        pen = Item.objects.create(
            category=self.category, name="Pen", price=3, created_by=self.seller_a
        )
        order = Order.objects.create(user=self.buyer, **ADDRESS)
        OrderItem.objects.create(order=order, product=pen, price="3.00", quantity=1)
        self.client.force_login(self.seller_a)

        response = self.client.get(self.url)

        self.assertContains(response, f"Order #{order.id}")
        self.assertContains(response, "No payout yet", count=1)

    def test_each_seller_sees_only_their_own_lines_and_payout(self):
        self.client.force_login(self.seller_a)
        response_a = self.client.get(self.url)
        self.client.force_login(self.seller_b)
        response_b = self.client.get(self.url)

        self.assertNotContains(response_a, "Lamp")
        self.assertNotContains(response_a, "$40.00")
        self.assertNotContains(response_a, "$36.00")
        self.assertNotContains(response_a, "Payout failed")

        self.assertNotContains(response_b, "Book")
        self.assertNotContains(response_b, "$22.50")
        self.assertNotContains(response_b, "Paid out")
        self.assertContains(response_b, "Lamp, 1 &times; $40.00")
        self.assertContains(response_b, "&minus;$4.00")
        self.assertContains(response_b, "$36.00")
        self.assertContains(response_b, "Payout failed, we're looking into it")

    def test_seller_without_sales_sees_empty_state(self):
        self.client.force_login(User.objects.create_user("newbie", password="pw"))

        response = self.client.get(self.url)

        self.assertContains(response, "No sales yet")
        self.assertContains(response, 'class="empty-state')
