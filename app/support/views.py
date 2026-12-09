from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import ChatMessage, ChatSession, SupportFeedback


def _can_access(session, user):
    if session.user_id is None:
        return True
    return user.is_authenticated and session.user_id == user.id


class FeedbackCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'support'

    def post(self, request):
        message = (request.data.get('message') or '').strip()
        if not message:
            return Response({'message': 'A message is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if len(message) > 5000:
            return Response({'message': 'Message is too long.'}, status=status.HTTP_400_BAD_REQUEST)
        feedback = SupportFeedback.objects.create(
            user=request.user if request.user.is_authenticated else None,
            topic=(request.data.get('topic') or 'general')[:80],
            name=(request.data.get('name') or '')[:150],
            email=(request.data.get('email') or '')[:254],
            message=message,
            concerns_misleading_credential=bool(request.data.get('concerns_misleading_credential')),
        )
        return Response({'id': str(feedback.id)}, status=status.HTTP_201_CREATED)


class ChatSessionCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'support'

    def post(self, request):
        session = ChatSession.objects.create(
            user=request.user if request.user.is_authenticated else None
        )
        return Response({'id': str(session.id), 'messages': []}, status=status.HTTP_201_CREATED)


class ChatSessionDetailView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'support'

    def get(self, request, session_id):
        session = get_object_or_404(ChatSession, pk=session_id)
        if not _can_access(session, request.user):
            return Response(status=status.HTTP_404_NOT_FOUND)
        messages = [
            {'id': str(item.id), 'sender': item.sender, 'content': item.content}
            for item in session.messages.all()
        ]
        return Response({'id': str(session.id), 'messages': messages})


class ChatMessageCreateView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'support'

    def post(self, request, session_id):
        session = get_object_or_404(ChatSession, pk=session_id)
        if not _can_access(session, request.user):
            return Response(status=status.HTTP_404_NOT_FOUND)
        content = (request.data.get('content') or request.POST.get('content') or '').strip()
        if not content:
            return Response({'message': 'A message is required.'}, status=status.HTTP_400_BAD_REQUEST)
        if len(content) > 5000:
            return Response({'message': 'Message is too long.'}, status=status.HTTP_400_BAD_REQUEST)
        ChatMessage.objects.create(session=session, sender='user', content=content)
        ChatMessage.objects.create(
            session=session,
            sender='assistant',
            content=(
                'Thanks for writing to AfriVate support. A person on the team can follow up '
                'from the Help Centre form if you need an account change.'
            ),
        )
        messages = [
            {'id': str(item.id), 'sender': item.sender, 'content': item.content}
            for item in session.messages.all()
        ]
        return Response({'id': str(session.id), 'messages': messages}, status=status.HTTP_201_CREATED)
