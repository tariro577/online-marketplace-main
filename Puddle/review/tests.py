from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from item.models import Category, Item
from orders.models import Order, OrderItem

from .models import Review

ADDRESS = {
    "first_name": "Ada",
    "last_name": "Lovelace",
    "email": "ada@example.com",
    "address": "12 Analytical Way",
    "postal_code": "10001",
    "city": "London",
}


class NewReviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = User.objects.create_user("seller", password="pw")
        cls.buyer = User.objects.create_user("buyer", password="pw")
        cls.stranger = User.objects.create_user("stranger", password="pw")
        category = Category.objects.create(name="Home")
        cls.item = Item.objects.create(
            category=category, name="Brass lamp", price=40, created_by=cls.seller
        )
        order = Order.objects.create(user=cls.buyer, paid=True, **ADDRESS)
        OrderItem.objects.create(order=order, product=cls.item, price="40.00", quantity=1)

    def setUp(self):
        self.url = reverse("review:new", args=[self.item.id])

    def test_eligible_buyer_sees_item_and_cancel_link(self):
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, "Rate seller")
        self.assertContains(response, 'For your purchase of "Brass lamp"')
        self.assertContains(
            response,
            f'<a href="{reverse("item:detail", args=[self.item.id])}" class="btn btn-secondary">Cancel</a>',
            html=True,
        )

    def test_post_without_rating_shows_error_and_creates_no_review(self):
        self.client.force_login(self.buyer)

        response = self.client.post(self.url, {"comment": "Nice"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="id_rating_error"')
        self.assertContains(response, "This field is required.")
        self.assertFalse(Review.objects.exists())

    def test_non_buyer_gets_404(self):
        self.client.force_login(self.stranger)

        response = self.client.get(self.url)

        self.assertContains(response, "Page not found", status_code=404)
