from django.conf import settings
from django.db import models


class SupportFeedback(models.Model):
    """Help Centre contact / feedback form submissions."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="support_feedback",
    )
    topic = models.CharField(max_length=100, default="general")
    name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(max_length=256, blank=True)
    message = models.TextField()
    concerns_misleading_credential = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Feedback {self.id} ({self.topic})"


class ChatSession(models.Model):
    """One support chat session owned by a user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="support_chat_sessions",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"ChatSession {self.id} user={self.user_id}"


class ChatMessage(models.Model):
    SENDER_USER = "user"
    SENDER_BOT = "bot"
    SENDER_CHOICES = [
        (SENDER_USER, "User"),
        (SENDER_BOT, "Bot"),
    ]

    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.CharField(max_length=10, choices=SENDER_CHOICES)
    content = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Msg {self.id} ({self.sender})"
