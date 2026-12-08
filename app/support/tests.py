from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from support.models import ChatSession, SupportFeedback

User = get_user_model()


def make_user(email="user@example.com", username="user1", role="pathfinder"):
    return User.objects.create_user(
        email=email,
        username=username,
        password="Testpass123!",
        role=role,
        is_email_verified=True,
    )


class SupportFeedbackTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user()
        self.url = "/api/support/feedback/"

    def test_feedback_requires_auth(self):
        resp = self.client.post(self.url, {"message": "hello"}, format="json")
        self.assertEqual(resp.status_code, 401)

    def test_feedback_create_and_list_own(self):
        self.client.force_authenticate(user=self.user)
        resp = self.client.post(
            self.url,
            {
                "topic": "general",
                "name": "Test User",
                "email": "user@example.com",
                "message": "Need help with credentials",
                "concerns_misleading_credential": False,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(SupportFeedback.objects.filter(user=self.user).count(), 1)

        other = make_user(email="other@example.com", username="other1")
        SupportFeedback.objects.create(user=other, message="secret", topic="billing")

        list_resp = self.client.get(self.url)
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.data), 1)
        self.assertEqual(list_resp.data[0]["message"], "Need help with credentials")

    def test_feedback_empty_message_400(self):
        self.client.force_authenticate(user=self.user)
        resp = self.client.post(self.url, {"message": "  "}, format="json")
        self.assertEqual(resp.status_code, 400)


class SupportChatTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user()
        self.other = make_user(email="other@example.com", username="other1")

    def test_create_session_requires_auth(self):
        resp = self.client.post("/api/support/chat/sessions/", {}, format="json")
        self.assertEqual(resp.status_code, 401)

    def test_create_session_and_post_message(self):
        self.client.force_authenticate(user=self.user)
        create = self.client.post("/api/support/chat/sessions/", {}, format="json")
        self.assertEqual(create.status_code, 201)
        session_id = create.data["id"]
        self.assertTrue(session_id)
        self.assertGreaterEqual(len(create.data.get("messages", [])), 1)

        detail = self.client.get(f"/api/support/chat/sessions/{session_id}/")
        self.assertEqual(detail.status_code, 200)

        msg = self.client.post(
            f"/api/support/chat/sessions/{session_id}/messages/",
            {"content": "How do tiers work?"},
            format="json",
        )
        self.assertEqual(msg.status_code, 201)
        senders = [m["sender"] for m in msg.data["messages"]]
        self.assertIn("user", senders)
        self.assertIn("bot", senders)
        last = msg.data["messages"][-1]
        self.assertEqual(last["sender"], "bot")
        self.assertTrue(last["content"])

    def test_cannot_post_to_another_users_session(self):
        other_session = ChatSession.objects.create(user=self.other)
        self.client.force_authenticate(user=self.user)
        resp = self.client.post(
            f"/api/support/chat/sessions/{other_session.id}/messages/",
            {"content": "hi"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_cannot_get_another_users_session(self):
        other_session = ChatSession.objects.create(user=self.other)
        self.client.force_authenticate(user=self.user)
        resp = self.client.get(f"/api/support/chat/sessions/{other_session.id}/")
        self.assertEqual(resp.status_code, 404)
