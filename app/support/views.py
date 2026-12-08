import logging

from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import ChatMessage, ChatSession, SupportFeedback
from .serializers import (
    ChatMessageCreateSerializer,
    ChatSessionSerializer,
    SupportFeedbackSerializer,
)

logger = logging.getLogger(__name__)

BOT_REPLY = (
    "Thank you for your message. I am here to help answer questions about AfriVate, "
    "credentials, or guide you through volunteer & organization tools."
)


class SupportFeedbackListCreateView(generics.ListCreateAPIView):
    """GET/POST /api/support/feedback/ — own feedback only."""

    authentication_classes = (JWTAuthentication,)
    permission_classes = (IsAuthenticated,)
    serializer_class = SupportFeedbackSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "support_feedback"

    def get_queryset(self):
        return SupportFeedback.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ChatSessionCreateView(APIView):
    """POST /api/support/chat/sessions/"""

    authentication_classes = (JWTAuthentication,)
    permission_classes = (IsAuthenticated,)
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "support_chat"

    def post(self, request, *args, **kwargs):
        session = ChatSession.objects.create(user=request.user)
        ChatMessage.objects.create(
            session=session,
            sender=ChatMessage.SENDER_BOT,
            content=(
                "Hello. I can help explain AfriVate credentials, organization tiers, "
                "and volunteer workflows. What would you like to know?"
            ),
        )
        return Response(ChatSessionSerializer(session).data, status=status.HTTP_201_CREATED)


class ChatSessionDetailView(generics.RetrieveAPIView):
    """GET /api/support/chat/sessions/<id>/"""

    authentication_classes = (JWTAuthentication,)
    permission_classes = (IsAuthenticated,)
    serializer_class = ChatSessionSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "support_chat"

    def get_queryset(self):
        return ChatSession.objects.filter(user=self.request.user).prefetch_related("messages")


class ChatMessageCreateView(APIView):
    """POST /api/support/chat/sessions/<id>/messages/"""

    authentication_classes = (JWTAuthentication,)
    permission_classes = (IsAuthenticated,)
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "support_chat"

    def post(self, request, session_id, *args, **kwargs):
        try:
            session = ChatSession.objects.get(pk=session_id)
        except ChatSession.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        if session.user_id != request.user.id:
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)

        serializer = ChatMessageCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        content = serializer.validated_data["content"]

        ChatMessage.objects.create(
            session=session,
            sender=ChatMessage.SENDER_USER,
            content=content,
        )
        ChatMessage.objects.create(
            session=session,
            sender=ChatMessage.SENDER_BOT,
            content=BOT_REPLY,
        )
        session.save(update_fields=["updated_at"])

        session = ChatSession.objects.prefetch_related("messages").get(pk=session.pk)
        return Response(ChatSessionSerializer(session).data, status=status.HTTP_201_CREATED)
