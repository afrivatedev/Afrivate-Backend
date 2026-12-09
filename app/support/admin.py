from django.contrib import admin

from .models import ChatMessage, ChatSession, SupportFeedback

admin.site.register(SupportFeedback)
admin.site.register(ChatSession)
admin.site.register(ChatMessage)
