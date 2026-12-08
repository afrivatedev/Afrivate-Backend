from django.test import SimpleTestCase, override_settings

from Authentication.utils import formatted_from_email, send_signup_otp_email


class FormattedFromEmailTests(SimpleTestCase):
    @override_settings(DEFAULT_FROM_EMAIL="noreply@afrivate.africa", EMAIL_FROM_NAME="AfriVate")
    def test_adds_display_name(self):
        self.assertEqual(formatted_from_email(), "AfriVate <noreply@afrivate.africa>")

    @override_settings(DEFAULT_FROM_EMAIL="AfriVate <info@afrivate.africa>", EMAIL_FROM_NAME="AfriVate")
    def test_keeps_existing_display_name(self):
        self.assertEqual(formatted_from_email(), "AfriVate <info@afrivate.africa>")


class SignupEmailCopyTests(SimpleTestCase):
    @override_settings(DEFAULT_FROM_EMAIL="noreply@afrivate.africa", EMAIL_FROM_NAME="AfriVate", RESEND_API_KEY="re_test")
    def test_signup_email_subject_greeting_and_from(self):
        captured = {}

        class FakeEmails:
            @staticmethod
            def send(params):
                captured.update(params)
                return {"id": "msg_1"}

        import Authentication.utils as utils

        original = utils.resend.Emails
        utils.resend.Emails = FakeEmails
        try:
            # Call the underlying function body (Celery task) synchronously.
            send_signup_otp_email.run("volunteer@example.com", "123456", "afrivatehrvolunteert_4199")
        finally:
            utils.resend.Emails = original

        self.assertEqual(captured["from"], "AfriVate <noreply@afrivate.africa>")
        self.assertEqual(captured["subject"], "Verify your AfriVate account")
        self.assertIn("Hello,", captured["html"])
        self.assertNotIn("afrivatehrvolunteert_4199", captured["html"])
        self.assertIn("AfriVate", captured["html"])
