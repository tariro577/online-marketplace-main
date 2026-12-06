from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from conversation.models import Conversation
from item.models import Category, Item
from orders.models import Order

from .models import Notification

ADDRESS = {
    "first_name": "Ada",
    "last_name": "Lovelace",
    "email": "ada@example.com",
    "address": "12 Analytical Way",
    "postal_code": "10001",
    "city": "London",
}


class NotificationListTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = User.objects.create_user("seller", password="pw")
        cls.buyer = User.objects.create_user("buyer", password="pw")
        category = Category.objects.create(name="Home")
        item = Item.objects.create(
            category=category, name="Brass lamp", price=40, created_by=cls.seller
        )
        cls.conversation = Conversation.objects.create(item=item)
        cls.conversation.members.add(cls.buyer, cls.seller)
        cls.order = Order.objects.create(user=cls.buyer, paid=True, **ADDRESS)

    def setUp(self):
        self.url = reverse("notification:list")

    def test_no_notifications_shows_empty_state(self):
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, "You're all caught up.")
        self.assertContains(response, 'class="empty-state')
        self.assertNotContains(response, "Mark all as read")

    def test_unread_notice_is_marked_and_offers_mark_all(self):
        Notification.objects.create(
            recipient=self.buyer, kind=Notification.Kind.ORDER_PAID, order=self.order
        )
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, '<span class="sr-only">Unread: </span>', html=True)
        self.assertContains(response, "Mark all as read")
        self.assertContains(response, "border-l-forest")

    def test_read_notices_hide_mark_all(self):
        Notification.objects.create(
            recipient=self.buyer,
            kind=Notification.Kind.ORDER_PAID,
            order=self.order,
            is_read=True,
        )
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, f"Your order #{self.order.id} has been paid.")
        self.assertNotContains(response, "Unread:")
        self.assertNotContains(response, "Mark all as read")

    def test_each_kind_renders_text_and_open_label(self):
        Notification.objects.create(
            recipient=self.seller,
            kind=Notification.Kind.MESSAGE,
            actor=self.buyer,
            conversation=self.conversation,
        )
        Notification.objects.create(
            recipient=self.seller, kind=Notification.Kind.ORDER_PAID, order=self.order
        )
        Notification.objects.create(
            recipient=self.seller, kind=Notification.Kind.ITEM_SOLD, order=self.order
        )
        self.client.force_login(self.seller)

        response = self.client.get(self.url)

        self.assertContains(response, "buyer sent you a message about Brass lamp")
        self.assertContains(response, f"Your order #{self.order.id} has been paid.")
        self.assertContains(response, f"Order #{self.order.id} for your item has been paid.")
        for kind in ("message", "order", "sale"):
            self.assertContains(
                response, f'<span class="sr-only"> {kind} notification</span>', count=1
            )
        self.assertContains(response, "<time datetime=", count=3)

    def test_other_users_notifications_never_appear(self):
        Notification.objects.create(
            recipient=self.seller,
            kind=Notification.Kind.MESSAGE,
            actor=self.buyer,
            conversation=self.conversation,
        )
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, "You're all caught up.")
        self.assertNotContains(response, "sent you a message")
