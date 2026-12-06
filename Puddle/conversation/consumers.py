# conversation/consumers.py
import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth.models import User
from .models import Conversation, ConversationMessage

logger = logging.getLogger(__name__)


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_name = self.scope["url_route"]["kwargs"]["room_name"]
        self.room_group_name = f"chat_{self.room_name}"
        self.user = self.scope["user"]

        if not self.user.is_authenticated:
            await self.close()
            return

        self.conversation = await self.get_conversation_for_member(
            self.room_name, self.user
        )
        if self.conversation is None:
            await self.close()
            return

        # Join the room group
        await self.channel_layer.group_add(self.room_group_name, self.channel_name)

        await self.accept()

    async def disconnect(self, close_code):
        # Leave the room group
        await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def receive(self, text_data):
        text_data_json = json.loads(text_data)
        message = text_data_json.get("message", "").strip()
        if not message:
            return

        # The socket outlives the session check done in connect, so a user
        # suspended mid-chat is caught here and disconnected.
        if not await User.objects.filter(pk=self.user.pk, is_active=True).aexists():
            await self.close()
            return

        # Authorship always comes from the authenticated connection, never
        # from the client payload - see F-10 in blueprint/context/findings.md.
        await self.save_message(self.conversation, self.user, message)

        logger.debug(f"Received message from {self.user.username}: {message}")

        # Send message to room group
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                "type": "chat_message",
                "message": message,
                "created_by": self.user.username,
            },
        )

    async def chat_message(self, event):
        message = event["message"]
        created_by = event["created_by"]

        logger.debug(f"Sending message from {created_by}: {message}")

        # Send message to WebSocket
        await self.send(
            text_data=json.dumps({"message": message, "created_by": created_by})
        )

    async def get_conversation_for_member(self, room_name, user):
        try:
            return await Conversation.objects.filter(members=user).aget(id=room_name)
        except Conversation.DoesNotExist:
            return None

    async def save_message(self, conversation, user, message):
        await ConversationMessage.objects.acreate(
            conversation=conversation,
            created_by=user,
            content=message,  # Ensure this matches the field name in your model
        )
