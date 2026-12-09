import logging
import re
import threading

import resend
from django.conf import settings
from django.db import transaction
from celery import shared_task

resend.api_key = settings.RESEND_API_KEY

_GENERATED_USERNAME = re.compile(r"_\d+$")


def greeting_line(name):
    """Neutral greeting until the person has a real name.

    Sign-up usernames are generated (for example afrivatehrvolunteert_4199).
    Those must not appear in the email.
    """
    cleaned = (name or "").strip()
    if not cleaned or cleaned.lower() in {"user", "none"}:
        return "Hello,"
    if "@" in cleaned or " " not in cleaned and _GENERATED_USERNAME.search(cleaned):
        return "Hello,"
    return f"Dear {cleaned},"


def formatted_from():
    """Display name is AfriVate. The mailbox itself stays in DEFAULT_FROM_EMAIL
    until DNS for afrivate.africa is ready. Do not hard-code a new From domain here.
    """
    raw = (getattr(settings, "DEFAULT_FROM_EMAIL", None) or "").strip()
    if "<" in raw and raw.endswith(">"):
        email = raw[raw.rfind("<") + 1:-1].strip()
    else:
        email = raw
    if "@" not in email:
        email = "info@afrivate.africa"
    return f"AfriVate <{email}>"


def send_in_background(task, *args):
    """Send after the current transaction commits, off the request thread.

    Render sign-up was waiting on the email provider before it could respond.
    A daemon thread keeps delivery on the web process when a Celery worker is
    not running. The request returns as soon as the thread is started.
    """
    def _run():
        try:
            task(*args)
        except Exception:
            logging.exception("Background email failed")

    transaction.on_commit(
        lambda: threading.Thread(target=_run, daemon=True, name="afrivate-email").start()
    )


def _html_paragraphs(*lines):
    return "".join(f"<p>{line}</p>" for line in lines)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_signup_otp_email(self, email, otp, username="User"):
    """Send OTP email for new user registration"""
    hello = greeting_line(username)
    try:
        params: resend.Emails.SendParams = {
            "from": formatted_from(),
            "to": [email],
            "subject": "Verify your AfriVate account",
            "html": _html_paragraphs(
                hello,
                "Welcome to AfriVate.",
                f"Your verification code is: {otp}",
                "This code is valid for 10 minutes.",
                "If you did not create an account, you can ignore this email.",
            ),
        }
        resend.Emails.send(params)
        logging.info("Signup OTP sent")
        return True
    except Exception as e:
        logging.error(f"Failed to send signup OTP: {e}")
        raise self.retry(exc=e)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def sendotp_via_email(self, email, otp, username="User"):
    """Send OTP to the specified email address"""
    hello = greeting_line(username)
    try:
        params: resend.Emails.SendParams = {
            "from": formatted_from(),
            "to": [email],
            "subject": "Password reset code - AfriVate",
            "html": _html_paragraphs(
                hello,
                "You requested a password reset.",
                f"Your code is: {otp}",
                "This code expires in 10 minutes.",
                "If you did not request this, you can ignore this email.",
            ),
        }
        resend.Emails.send(params)
        logging.info("Password reset OTP sent")
        return True
    except Exception as e:
        logging.error(f"Failed to send password reset OTP: {e}")
        raise self.retry(exc=e)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_welcome_email(self, email, name="User"):
    """Send welcome email after email is verified"""
    hello = greeting_line(name)
    try:
        params: resend.Emails.SendParams = {
            "from": formatted_from(),
            "to": [email],
            "subject": "Welcome to AfriVate",
            "html": _html_paragraphs(
                hello,
                "Your email has been verified. Welcome to AfriVate.",
            ),
        }
        resend.Emails.send(params)
        logging.info("Welcome email sent")
        return True
    except Exception as e:
        logging.error(f"Failed to send welcome email: {e}")
        raise self.retry(exc=e)
