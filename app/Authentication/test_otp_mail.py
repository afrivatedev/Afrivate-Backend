from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from Authentication.utils import deliver_html_email, delivery_from, send_login_otp_email, send_signup_otp_email

User = get_user_model()


@override_settings(
    DEFAULT_FROM_EMAIL="info@afrivate.org",
    EMAIL_HOST_USER="mailer@gmail.com",
    EMAIL_HOST_PASSWORD="local-test-only",
    RESEND_API_KEY="re_test",
)
class OtpMailDeliveryTests(TestCase):
    def test_expired_domain_is_not_sent_through_resend(self):
        header, use_resend = delivery_from()
        self.assertFalse(use_resend)
        self.assertIn("mailer@gmail.com", header)

    @patch("django.core.mail.EmailMultiAlternatives.send", return_value=1)
    @patch("resend.Emails.send")
    def test_delivery_uses_smtp_when_the_from_domain_expired(self, resend_send, smtp_send):
        sent = deliver_html_email("Verify your AfriVate account", "person@example.com", "<p>code</p>")
        self.assertTrue(sent)
        resend_send.assert_not_called()
        smtp_send.assert_called_once()

    @patch("django.core.mail.EmailMultiAlternatives.send", side_effect=OSError("smtp down"))
    def test_delivery_reports_failure_when_smtp_refuses(self, _smtp_send):
        sent = deliver_html_email("Verify your AfriVate account", "person@example.com", "<p>code</p>")
        self.assertFalse(sent)


@override_settings(
    DEFAULT_FROM_EMAIL="noreply@mail.afrivate.africa",
    EMAIL_HOST_USER="mailer@gmail.com",
    EMAIL_HOST_PASSWORD="local-test-only",
    RESEND_API_KEY="re_test",
    FRONTEND_URL="https://afrivate-volunteer-module-frontend.vercel.app",
)
class BrandedMailTests(TestCase):
    def test_verified_subdomain_uses_resend(self):
        header, use_resend = delivery_from()
        self.assertTrue(use_resend)
        self.assertEqual(header, "AfriVate <noreply@mail.afrivate.africa>")

    @patch("resend.Emails.send")
    def test_signup_email_uses_the_brand_layout(self, resend_send):
        sent = send_signup_otp_email(
            "person@example.com",
            "123456",
            "afrivatehrvolunteert_4199",
        )
        self.assertTrue(sent)
        html = resend_send.call_args[0][0]["html"]
        self.assertIn("123456", html)
        self.assertIn("#8D4087", html)
        self.assertIn("Elevating Life in Africa", html)
        self.assertIn("Abuja, Nigeria", html)
        self.assertIn("AfriVate", html)
        self.assertIn("Confirm your email", html)
        self.assertIn("max-width: 520px", html)
        self.assertIn("header-copy", html)
        self.assertIn("footer-col", html)
        self.assertIn("support@afrivate.africa<br>afrivate.africa", html)
        self.assertNotIn("afrivatehrvolunteert_4199", html)
        self.assertNotIn("afrivate.org", html)
        self.assertNotIn("413 The Fusion", html)
        self.assertNotIn("#6A00B1", html)

    @patch("resend.Emails.send")
    def test_login_email_uses_the_brand_layout(self, resend_send):
        sent = send_login_otp_email("person@example.com", "654321", "afrivatehrvolunteert_4199")
        self.assertTrue(sent)
        html = resend_send.call_args[0][0]["html"]
        self.assertIn("654321", html)
        self.assertIn("Enter this code to sign in", html)
        self.assertIn("10 minutes", html)
        self.assertNotIn("afrivatehrvolunteert_4199", html)
        self.assertNotIn("afrivate.org", html)


@override_settings(
    DEFAULT_FROM_EMAIL="info@afrivate.org",
    EMAIL_HOST_USER="mailer@gmail.com",
    EMAIL_HOST_PASSWORD="local-test-only",
)
class ResendOtpViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="otpuser",
            email="otpuser@example.com",
            password="password123",
            role="pathfinder",
            is_email_verified=False,
        )
        self.client = APIClient()

    @patch("Authentication.views.send_signup_otp_email", return_value=False)
    def test_resend_says_when_the_code_was_not_sent(self, _send):
        response = self.client.post(
            "/api/auth/resend-otp/",
            {"email": "otpuser@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, 503)
        self.assertIn("could not send", response.data["error"])
