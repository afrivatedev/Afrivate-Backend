from django.urls import path

from .views import (
    ChatMessageCreateView,
    ChatSessionCreateView,
    ChatSessionDetailView,
    SupportFeedbackListCreateView,
)

app_name = "support"

urlpatterns = [
    path("feedback/", SupportFeedbackListCreateView.as_view(), name="feedback"),
    path("chat/sessions/", ChatSessionCreateView.as_view(), name="chat-session-create"),
    path("chat/sessions/<int:pk>/", ChatSessionDetailView.as_view(), name="chat-session-detail"),
    path(
        "chat/sessions/<int:session_id>/messages/",
        ChatMessageCreateView.as_view(),
        name="chat-message-create",
    ),
]
