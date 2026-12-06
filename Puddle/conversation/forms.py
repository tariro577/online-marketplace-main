from django import forms

from core.forms import StyledFormMixin

from .models import ConversationMessage


class ConversationMessageForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ConversationMessage
        fields = ("content",)
        labels = {"content": "Message"}
