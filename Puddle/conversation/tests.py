from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from item.models import Category, Item

from .models import Conversation, ConversationMessage


def make_conversation(item, *members):
    conversation = Conversation.objects.create(item=item)
    conversation.members.add(*members)
    return conversation


def member_line(username):
    return f'<p class="truncate font-medium text-ink">{username}</p>'


class ConversationTestData(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.seller = User.objects.create_user("seller", password="pw")
        cls.buyer = User.objects.create_user("buyer", password="pw")
        cls.other = User.objects.create_user("other", password="pw")
        cls.category = Category.objects.create(name="Home")
        cls.item = Item.objects.create(
            category=cls.category, name="Brass lamp", price=40, created_by=cls.seller
        )


class InboxTests(ConversationTestData):
    def setUp(self):
        self.url = reverse("conversation:inbox")

    def test_user_without_conversations_sees_empty_state(self):
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, "No conversations yet")
        self.assertContains(response, 'class="empty-state')
        self.assertContains(response, reverse("item:items"))

    def test_row_shows_other_member_item_and_truncated_latest_message(self):
        conversation = make_conversation(self.item, self.buyer, self.seller)
        ConversationMessage.objects.create(
            conversation=conversation, created_by=self.buyer, content="Is it still here?"
        )
        ConversationMessage.objects.create(
            conversation=conversation, created_by=self.seller, content="x" * 100
        )
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, reverse("conversation:detail", args=[conversation.id]))
        self.assertContains(response, member_line("seller"), html=True)
        self.assertNotContains(response, member_line("buyer"), html=True)
        self.assertContains(response, "Brass lamp")
        self.assertContains(response, "x" * 79 + "…")
        self.assertNotContains(response, "x" * 80)
        self.assertNotContains(response, "Is it still here?")
        self.assertContains(response, "<time datetime=")

    def test_conversation_without_messages_says_so(self):
        make_conversation(self.item, self.buyer, self.seller)
        self.client.force_login(self.seller)

        response = self.client.get(self.url)

        self.assertContains(response, "No messages yet")
        self.assertContains(response, member_line("buyer"), html=True)
        self.assertNotContains(response, member_line("seller"), html=True)

    def test_other_users_conversations_never_appear(self):
        conversation = make_conversation(self.item, self.buyer, self.seller)
        ConversationMessage.objects.create(
            conversation=conversation, created_by=self.buyer, content="Private note"
        )
        self.client.force_login(self.other)

        response = self.client.get(self.url)

        self.assertContains(response, "No conversations yet")
        self.assertNotContains(response, "Private note")
        self.assertNotContains(response, reverse("conversation:detail", args=[conversation.id]))


class DetailTests(ConversationTestData):
    def setUp(self):
        self.conversation = make_conversation(self.item, self.buyer, self.seller)
        self.url = reverse("conversation:detail", args=[self.conversation.id])

    def test_non_member_gets_404(self):
        self.client.force_login(self.other)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page not found", status_code=404)

    def test_missing_conversation_gets_404(self):
        self.client.force_login(self.buyer)

        response = self.client.get(reverse("conversation:detail", args=[999999]))

        self.assertEqual(response.status_code, 404)

    def test_messages_render_oldest_first_with_you_label(self):
        ConversationMessage.objects.create(
            conversation=self.conversation, created_by=self.buyer, content="First from buyer"
        )
        ConversationMessage.objects.create(
            conversation=self.conversation, created_by=self.seller, content="Reply from seller"
        )
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)
        html = response.content.decode()

        self.assertLess(html.index("First from buyer"), html.index("Reply from seller"))
        self.assertContains(response, '<p class="font-semibold">You</p>', count=1)
        self.assertContains(response, '<p class="font-semibold">seller</p>', count=1)
        self.assertNotContains(response, "No messages yet. Say hello.")

    def test_empty_conversation_invites_a_first_message(self):
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, "No messages yet. Say hello.")
        self.assertContains(response, 'role="log"')
        self.assertContains(response, 'aria-label="Messages"')

    def test_page_has_fallback_form_and_chat_hooks(self):
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, f'action="{self.url}"')
        self.assertContains(response, 'method="post"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'name="content"')
        self.assertContains(response, f'data-conversation-id="{self.conversation.id}"')
        self.assertContains(response, 'data-username="buyer"')
        self.assertContains(response, "data-chat-status")
        self.assertContains(response, "js/chat.js")
        self.assertContains(response, reverse("conversation:inbox"))
        self.assertContains(response, reverse("item:detail", args=[self.item.id]))

    def test_removed_and_sold_item_shows_badges_without_link(self):
        Item.objects.filter(pk=self.item.pk).update(is_removed=True, is_sold=True)
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, "Listing removed")
        self.assertContains(response, '<span class="badge badge-neutral">Sold</span>', html=True)
        self.assertNotContains(response, reverse("item:detail", args=[self.item.id]))

    def test_fallback_post_creates_message_and_redirects_back(self):
        self.client.force_login(self.buyer)

        response = self.client.post(self.url, {"content": "Sent without JavaScript"})

        self.assertRedirects(response, self.url)
        message = ConversationMessage.objects.get(conversation=self.conversation)
        self.assertEqual(message.content, "Sent without JavaScript")
        self.assertEqual(message.created_by, self.buyer)

    def test_message_markup_is_escaped(self):
        ConversationMessage.objects.create(
            conversation=self.conversation,
            created_by=self.seller,
            content="<script>alert(1)</script>",
        )
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")


class NewConversationTests(ConversationTestData):
    def setUp(self):
        self.url = reverse("conversation:new", args=[self.item.id])

    def test_get_names_seller_and_item(self):
        self.client.force_login(self.buyer)

        response = self.client.get(self.url)

        self.assertContains(response, "Message seller")
        self.assertContains(response, "About Brass lamp")
        self.assertContains(response, reverse("item:detail", args=[self.item.id]))

    def test_empty_post_shows_field_error(self):
        self.client.force_login(self.buyer)

        response = self.client.post(self.url, {"content": ""})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'role="alert"')
        self.assertContains(response, "This field is required.")
        self.assertFalse(Conversation.objects.exists())

    def test_own_item_redirects_to_dashboard(self):
        self.client.force_login(self.seller)

        response = self.client.get(self.url)

        self.assertRedirects(response, reverse("dashboard:index"), fetch_redirect_response=False)
