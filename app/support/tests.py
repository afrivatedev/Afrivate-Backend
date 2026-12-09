from django.test import TestCase
from rest_framework.test import APIClient

from user_database.models import CustomUser


class SupportApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_feedback_and_chat(self):
        feedback = self.client.post(
            '/api/support/feedback/',
            {'topic': 'general', 'name': 'Ada', 'email': 'ada@example.com', 'message': 'Need help'},
            format='json',
        )
        self.assertEqual(feedback.status_code, 201)

        created = self.client.post('/api/support/chat/sessions/', {}, format='json')
        self.assertEqual(created.status_code, 201)
        session_id = created.data['id']

        message = self.client.post(
            f'/api/support/chat/sessions/{session_id}/messages/',
            {'content': 'Hello'},
            format='json',
        )
        self.assertEqual(message.status_code, 201)
        self.assertGreaterEqual(len(message.data['messages']), 2)
        self.assertEqual(message.data['messages'][0]['content'], 'Hello')

    def test_other_user_cannot_read_a_owned_session(self):
        owner = CustomUser.objects.create_user(
            username='owner_support', email='owner_support@example.com', password='Pass123!', role='pathfinder'
        )
        other = CustomUser.objects.create_user(
            username='other_support', email='other_support@example.com', password='Pass123!', role='pathfinder'
        )
        self.client.force_authenticate(owner)
        created = self.client.post('/api/support/chat/sessions/', {}, format='json')
        session_id = created.data['id']
        self.client.force_authenticate(other)
        denied = self.client.get(f'/api/support/chat/sessions/{session_id}/')
        self.assertEqual(denied.status_code, 404)
