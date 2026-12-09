from django.urls import path

from .views import ChatMessageCreateView, ChatSessionCreateView, ChatSessionDetailView, FeedbackCreateView

urlpatterns = [
    path('feedback/', FeedbackCreateView.as_view(), name='support-feedback'),
    path('chat/sessions/', ChatSessionCreateView.as_view(), name='support-chat-session-create'),
    path('chat/sessions/<uuid:session_id>/', ChatSessionDetailView.as_view(), name='support-chat-session-detail'),
    path('chat/sessions/<uuid:session_id>/messages/', ChatMessageCreateView.as_view(), name='support-chat-message'),
]
