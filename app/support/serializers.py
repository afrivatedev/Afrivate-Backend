from rest_framework import serializers

from .models import ChatMessage, ChatSession, SupportFeedback


class SupportFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupportFeedback
        fields = (
            "id",
            "topic",
            "name",
            "email",
            "message",
            "concerns_misleading_credential",
            "created_at",
        )
        read_only_fields = ("id", "created_at")

    def validate_message(self, value):
        text = (value or "").strip()
        if not text:
            raise serializers.ValidationError("Message is required.")
        if len(text) > 5000:
            raise serializers.ValidationError("Message is too long.")
        return text


class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ("id", "sender", "content", "created_at")
        read_only_fields = fields


class ChatSessionSerializer(serializers.ModelSerializer):
    messages = ChatMessageSerializer(many=True, read_only=True)

    class Meta:
        model = ChatSession
        fields = ("id", "created_at", "updated_at", "messages")
        read_only_fields = fields


class ChatMessageCreateSerializer(serializers.Serializer):
    content = serializers.CharField(required=False, allow_blank=True, max_length=4000)

    def validate(self, attrs):
        content = (attrs.get("content") or "").strip()
        if not content:
            raise serializers.ValidationError({"content": ["Message content is required."]})
        attrs["content"] = content
        return attrs
