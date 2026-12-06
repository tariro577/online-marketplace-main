from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.sessions.middleware import SessionMiddleware
from django.test import RequestFactory, TestCase
from django.urls import reverse

from item.models import Category, Item
from payment.models import SellerAccount

from .cart import Cart


class CartTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seller = User.objects.create_user("seller", password="pw")
        category = Category.objects.create(name="Books")
        cls.book = Item.objects.create(
            category=category, name="Book", price=12.5, created_by=seller
        )
        cls.lamp = Item.objects.create(
            category=category, name="Lamp", price=40, created_by=seller
        )
        cls.pen = Item.objects.create(
            category=category, name="Pen", price=19.99, created_by=seller
        )

    def setUp(self):
        self.request = RequestFactory().get("/")
        SessionMiddleware(lambda request: None).process_request(self.request)
        self.cart = Cart(self.request)

    def test_new_cart_is_empty(self):
        self.assertEqual(self.request.session[settings.CART_SESSION_ID], {})
        self.assertEqual(len(self.cart), 0)
        self.assertEqual(self.cart.get_total_price(), 0)

    def test_add_sets_quantity_and_total(self):
        self.cart.add(self.book, quantity=2)

        self.assertEqual(len(self.cart), 2)
        total = self.cart.get_total_price()
        self.assertIsInstance(total, Decimal)
        self.assertEqual(total, Decimal("25.00"))

    def test_adding_same_item_increments_quantity(self):
        self.cart.add(self.book, quantity=2)
        self.cart.add(self.book, quantity=3)

        self.assertEqual(len(self.cart), 5)
        self.assertEqual(self.cart.get_total_price(), Decimal("62.50"))

    def test_override_quantity_replaces_quantity(self):
        self.cart.add(self.book, quantity=2)
        self.cart.add(self.book, quantity=4, override_quantity=True)

        self.assertEqual(len(self.cart), 4)
        self.assertEqual(self.cart.get_total_price(), Decimal("50.00"))

    def test_total_sums_every_line(self):
        self.cart.add(self.book, quantity=2)
        self.cart.add(self.lamp, quantity=1)

        self.assertEqual(len(self.cart), 3)
        self.assertEqual(self.cart.get_total_price(), Decimal("65.00"))

    def test_price_is_snapshotted_at_add_time(self):
        self.cart.add(self.lamp, quantity=1)
        self.lamp.price = 99
        self.lamp.save()

        self.assertEqual(self.cart.get_total_price(), Decimal("40"))

    def test_float_price_total_is_exact(self):
        self.cart.add(self.pen, quantity=3)

        self.assertEqual(self.cart.get_total_price(), Decimal("59.97"))

    def test_remove_deletes_line_and_marks_session_modified(self):
        self.cart.add(self.book, quantity=2)
        self.cart.add(self.lamp, quantity=1)
        self.request.session.modified = False

        self.cart.remove(self.book)

        self.assertTrue(self.request.session.modified)
        self.assertNotIn(str(self.book.id), self.cart.cart)
        self.assertEqual(len(self.cart), 1)
        self.assertEqual(self.cart.get_total_price(), Decimal("40"))

    def test_remove_missing_item_changes_nothing(self):
        self.cart.add(self.book, quantity=2)
        self.request.session.modified = False

        self.cart.remove(self.lamp)

        self.assertFalse(self.request.session.modified)
        self.assertEqual(len(self.cart), 2)
        self.assertEqual(self.cart.get_total_price(), Decimal("25.00"))

    def test_iterating_yields_item_price_and_line_total(self):
        self.cart.add(self.book, quantity=2)
        self.cart.add(self.pen, quantity=3)

        lines = {line["item"]: line for line in self.cart}

        self.assertEqual(set(lines), {self.book, self.pen})
        for item, quantity in ((self.book, 2), (self.pen, 3)):
            line = lines[item]
            self.assertIsInstance(line["item"], Item)
            self.assertIsInstance(line["price"], Decimal)
            self.assertEqual(line["quantity"], quantity)
            self.assertEqual(line["total_price"], line["price"] * quantity)
        self.assertEqual(lines[self.pen]["total_price"], Decimal("59.97"))

    def test_clear_removes_cart_from_session(self):
        self.cart.add(self.book, quantity=1)

        self.cart.clear()

        self.assertNotIn(settings.CART_SESSION_ID, self.request.session)


class CartDetailViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seller = User.objects.create_user("seller", password="pw")
        SellerAccount.objects.create(
            user=seller, stripe_account_id="acct_seller", transfers_active=True
        )
        category = Category.objects.create(name="Home")
        cls.book = Item.objects.create(
            category=category, name="Book", price=12.5, created_by=seller
        )
        cls.sofa = Item.objects.create(
            category=category, name="Sofa", price=1250, created_by=seller
        )

    def setUp(self):
        self.url = reverse("cart:cart_detail")

    def add_to_cart(self, item, quantity):
        self.client.post(
            reverse("cart:cart_add", args=[item.id]),
            {"quantity": quantity, "override": False},
        )

    def test_empty_cart_shows_empty_state_without_checkout(self):
        response = self.client.get(self.url)

        self.assertContains(response, "Your cart is empty")
        self.assertContains(response, 'class="empty-state')
        self.assertNotContains(response, reverse("orders:order_create"))

    def test_filled_cart_lists_lines_and_formatted_total(self):
        self.add_to_cart(self.book, 2)
        self.add_to_cart(self.sofa, 1)

        response = self.client.get(self.url)

        self.assertNotContains(response, "Your cart is empty")
        self.assertContains(response, reverse("item:detail", args=[self.book.id]))
        self.assertContains(response, reverse("item:detail", args=[self.sofa.id]))
        self.assertContains(response, "$12.50 each")
        self.assertContains(response, "$25.00")
        self.assertContains(response, "$1,250.00")
        self.assertContains(response, "$1,275.00")
        self.assertContains(response, reverse("orders:order_create"))

    def test_quantity_selects_have_unique_ids_and_labels(self):
        self.add_to_cart(self.book, 2)
        self.add_to_cart(self.sofa, 1)

        response = self.client.get(self.url)

        self.assertNotContains(response, 'id="id_quantity"')
        for item in (self.book, self.sofa):
            select_id = f"cart_{item.id}_quantity"
            self.assertContains(response, f'id="{select_id}"', count=1)
            self.assertContains(
                response,
                f'<label for="{select_id}" class="sr-only">'
                f"Quantity for {item.name}</label>",
                html=True,
            )
            self.assertContains(response, f"Remove {item.name} from cart")
        # the cart_add POST contract keeps its field names
        self.assertContains(response, 'name="quantity"', count=2)
        self.assertContains(response, 'name="override"', count=2)
