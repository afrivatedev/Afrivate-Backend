"""Remember me issues a longer refresh token and keeps that lifetime on refresh.

1. Password login without Remember me keeps a 6-hour refresh token.
2. Password login with Remember me keeps a 30-day refresh token.
3. Refreshing a remembered token still returns a 30-day refresh token.
4. Passwordless sign-in honours the same Remember me choice.
"""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from user_database.models import CustomUser, EmailVerification

TEST_CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
PASSWORD = 'GoodPass123!'


def refresh_lifetime(token):
    payload = RefreshToken(token)
    return timedelta(seconds=payload['exp'] - payload['iat'])


@override_settings(CACHES=TEST_CACHES)
class RememberMeTokenTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            username='rememberme',
            email='rememberme@example.com',
            password=PASSWORD,
            role='pathfinder',
            is_email_verified=True,
        )

    def _login(self, remember=None):
        body = {
            'username_or_email': 'rememberme@example.com',
            'password': PASSWORD,
        }
        if remember is not None:
            body['remember'] = remember
        return self.client.post('/api/auth/login/', body, format='json')

    def test_login_without_remember_keeps_a_six_hour_refresh_token(self):
        response = self._login(remember=False)
        self.assertEqual(response.status_code, 200)
        lifetime = refresh_lifetime(response.data['refresh'])
        self.assertAlmostEqual(lifetime.total_seconds(), timedelta(hours=6).total_seconds(), delta=5)
        self.assertFalse(RefreshToken(response.data['refresh']).payload.get('remember'))

    def test_login_with_remember_keeps_a_thirty_day_refresh_token(self):
        response = self._login(remember=True)
        self.assertEqual(response.status_code, 200)
        lifetime = refresh_lifetime(response.data['refresh'])
        self.assertAlmostEqual(lifetime.total_seconds(), timedelta(days=30).total_seconds(), delta=5)
        self.assertTrue(RefreshToken(response.data['refresh']).payload.get('remember'))

    def test_omitted_remember_defaults_to_a_session_refresh_token(self):
        response = self._login()
        self.assertEqual(response.status_code, 200)
        lifetime = refresh_lifetime(response.data['refresh'])
        self.assertAlmostEqual(lifetime.total_seconds(), timedelta(hours=6).total_seconds(), delta=5)

    def test_refresh_keeps_the_remember_me_lifetime(self):
        login = self._login(remember=True)
        refresh = self.client.post(
            '/api/auth/token/refresh/',
            {'refresh': login.data['refresh']},
            format='json',
        )
        self.assertEqual(refresh.status_code, 200)
        lifetime = refresh_lifetime(refresh.data['refresh'])
        self.assertAlmostEqual(lifetime.total_seconds(), timedelta(days=30).total_seconds(), delta=5)
        self.assertTrue(RefreshToken(refresh.data['refresh']).payload.get('remember'))

    def test_refresh_keeps_the_session_lifetime(self):
        login = self._login(remember=False)
        refresh = self.client.post(
            '/api/auth/token/refresh/',
            {'refresh': login.data['refresh']},
            format='json',
        )
        self.assertEqual(refresh.status_code, 200)
        lifetime = refresh_lifetime(refresh.data['refresh'])
        self.assertAlmostEqual(lifetime.total_seconds(), timedelta(hours=6).total_seconds(), delta=5)
        self.assertFalse(RefreshToken(refresh.data['refresh']).payload.get('remember'))

    def test_passwordless_verify_honours_remember_me(self):
        verification, otp = EmailVerification.create_otp_verification(
            email=self.user.email,
            verification_type='login',
            user=self.user,
            expiry_minutes=10,
        )
        response = self.client.post(
            '/api/auth/verify-login-otp/',
            {'email': self.user.email, 'otp': otp, 'remember': True},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        lifetime = refresh_lifetime(response.data['refresh'])
        self.assertAlmostEqual(lifetime.total_seconds(), timedelta(days=30).total_seconds(), delta=5)
        verification.refresh_from_db()
        self.assertTrue(verification.is_verified)
        self.assertGreater(RefreshToken(response.data['refresh'])['exp'], timezone.now().timestamp() + timedelta(days=29).total_seconds())
