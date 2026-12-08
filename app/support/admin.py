from django.contrib import admin

from .models import ChatMessage, ChatSession, SupportFeedback


@admin.register(SupportFeedback)
class SupportFeedbackAdmin(admin.ModelAdmin):
    list_display = ("id", "topic", "email", "user", "created_at")
    list_filter = ("topic", "concerns_misleading_credential")
    search_fields = ("email", "name", "message")


class ChatMessageInline(admin.TabularInline):
    model = ChatMessage
    extra = 0
    readonly_fields = ("sender", "content", "created_at")


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "created_at", "updated_at")
    inlines = [ChatMessageInline]
