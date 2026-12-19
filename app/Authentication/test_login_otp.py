"""Passwordless sign-in with a 6-digit email code.

1. A verified account can request a code and exchange it for tokens.
2. Unknown, unverified, inactive, and suspended accounts get the same generic reply and no mail.
3. A used or expired code cannot sign in.
4. A wrong code counts toward the sign-in lock.
5. The request reply does not include the account email.
"""
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from user_database.models import CustomUser, EmailVerification

TEST_CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}
GENERIC = "If this account exists, a sign-in code has been sent."


@override_settings(CACHES=TEST_CACHES)
class LoginOtpTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = CustomUser.objects.create_user(
            username='loginotp',
            email='loginotp@example.com',
            password='GoodPass123!',
            role='pathfinder',
            is_email_verified=True,
        )

    def _request(self, identifier='loginotp@example.com'):
        return self.client.post(
            '/api/auth/login-otp/',
            {'username_or_email': identifier},
            format='json',
        )

    def _verify(self, otp, email='loginotp@example.com'):
        return self.client.post(
            '/api/auth/verify-login-otp/',
            {'email': email, 'otp': otp},
            format='json',
        )

    @patch('Authentication.views.send_login_otp_email', return_value=True)
    def test_verified_user_can_sign_in_with_the_emailed_code(self, send_mail):
        requested = self._request()
        self.assertEqual(requested.status_code, 200)
        self.assertEqual(requested.data['message'], GENERIC)
        self.assertNotIn('email', requested.data)
        send_mail.assert_called_once()
        otp = send_mail.call_args[0][1]

        verified = self._verify(otp)
        self.assertEqual(verified.status_code, 200)
        self.assertTrue(verified.data.get('access'))
        self.assertTrue(verified.data.get('refresh'))
        self.assertEqual(verified.data['user']['role'], 'pathfinder')

        reused = self._verify(otp)
        self.assertEqual(reused.status_code, 400)

    @patch('Authentication.views.send_login_otp_email', return_value=True)
    def test_username_request_sends_to_the_account_email(self, send_mail):
        response = self._request('loginotp')
        self.assertEqual(response.status_code, 200)
        send_mail.assert_called_once()
        self.assertEqual(send_mail.call_args[0][0], 'loginotp@example.com')

    @patch('Authentication.views.send_login_otp_email', return_value=True)
    def test_unknown_email_gets_the_generic_reply_and_no_mail(self, send_mail):
        response = self._request('nobody@example.com')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['message'], GENERIC)
        send_mail.assert_not_called()

    @patch('Authentication.views.send_login_otp_email', return_value=True)
    def test_unverified_inactive_and_suspended_accounts_get_no_code(self, send_mail):
        self.user.is_email_verified = False
        self.user.save()
        self.assertEqual(self._request().status_code, 200)

        self.user.is_email_verified = True
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self._request().status_code, 200)

        self.user.is_active = True
        self.user.is_suspended = True
        self.user.save()
        self.assertEqual(self._request().status_code, 200)
        send_mail.assert_not_called()

    @patch('Authentication.views.send_login_otp_email', return_value=False)
    def test_failed_send_does_not_leave_a_usable_code(self, _send_mail):
        response = self._request()
        self.assertEqual(response.status_code, 503)
        self.assertFalse(
            EmailVerification.objects.filter(email=self.user.email, verification_type='login').exists()
        )

    @patch('Authentication.views.send_login_otp_email', return_value=True)
    def test_expired_code_is_rejected(self, send_mail):
        self._request()
        otp = send_mail.call_args[0][1]
        EmailVerification.objects.filter(email=self.user.email, verification_type='login').update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        response = self._verify(otp)
        self.assertEqual(response.status_code, 400)

    def test_wrong_code_is_rejected(self):
        EmailVerification.create_otp_verification(
            email=self.user.email,
            verification_type='login',
            user=self.user,
            expiry_minutes=10,
        )
        response = self._verify('000000')
        self.assertEqual(response.status_code, 400)

    def test_five_wrong_codes_lock_the_account(self):
        EmailVerification.create_otp_verification(
            email=self.user.email,
            verification_type='login',
            user=self.user,
            expiry_minutes=10,
        )
        for _ in range(5):
            self.assertEqual(self._verify('000000').status_code, 400)
        locked = self._verify('000000')
        self.assertEqual(locked.status_code, 429)
