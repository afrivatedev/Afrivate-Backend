import logging
import threading

import resend
from celery import shared_task
from django.conf import settings

resend.api_key = settings.RESEND_API_KEY

logger = logging.getLogger(__name__)


def formatted_from_email():
    """Resend/SendGrid From header: 'AfriVate <addr@domain>'."""
    raw = (settings.DEFAULT_FROM_EMAIL or "").strip()
    name = getattr(settings, "EMAIL_FROM_NAME", "AfriVate") or "AfriVate"
    if not raw:
        return name
    if "<" in raw:
        return raw
    return f"{name} <{raw}>"


def queue_signup_otp_email(email, otp, username="User"):
    """
    Send the signup OTP off the request path so registration returns quickly.

    Prefer Celery when USE_CELERY_EMAIL=1 and a worker is deployed. Otherwise use
    a daemon thread (web-only Render has no Celery worker today).
    """
    if getattr(settings, "USE_CELERY_EMAIL", False):
        send_signup_otp_email.delay(email, otp, username)
        return

    def _run():
        try:
            send_signup_otp_email(email, otp, username)
        except Exception as exc:  # pragma: no cover - logged for ops
            logger.error("Background signup OTP send failed for %s: %s", email, exc)

    threading.Thread(target=_run, daemon=True).start()


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_signup_otp_email(self, email, otp, username="User"):
    """Send OTP email for new user registration."""
    # Neutral greeting: signup usernames are often auto-generated.
    message = f"""
    Hello,

    Welcome to AfriVate!

    Your OTP for email verification is: {otp}

    This OTP is valid for 10 minutes.
    If you did not create an account, please ignore this email.
        """
    try:
        params: resend.Emails.SendParams = {
            "from": formatted_from_email(),
            "to": [email],
            "subject": "Verify your AfriVate account",
            "html": f"<p>{message}</p>",
        }

        resend.Emails.send(params)
        logger.info("Signup OTP sent to %s", email)
        return True

    except Exception as e:
        logger.error("Failed to send signup OTP to %s: %s", email, e)
        raise self.retry(exc=e)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def sendotp_via_email(self, email, otp, username="User"):
    """Send OTP to the specified email address."""
    message = f"""
    Hello,

    You requested a password reset.

    Your OTP is: {otp}

    This otp will expire in 10 minutes.
    If you didn't request this, please ignore this email.
        """

    try:
        params: resend.Emails.SendParams = {
            "from": formatted_from_email(),
            "to": [email],
            "subject": "Password Reset OTP - AfriVate",
            "html": f"<p>{message}</p>",
        }
        resend.Emails.send(params)
        logger.info("Password reset OTP sent to %s", email)
        return True

    except Exception as e:
        logger.error("Failed to send password reset OTP to %s: %s", email, e)
        raise self.retry(exc=e)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_welcome_email(self, email, name="User"):
    """Send welcome email after email is verified."""
    greeting_name = (name or "").strip()
    greeting = f"Dear {greeting_name}," if greeting_name and greeting_name.lower() != "user" else "Hello,"

    message = f"""
    {greeting}

    Your email has been verified. Welcome to AfriVate!
        """
    try:
        params: resend.Emails.SendParams = {
            "from": formatted_from_email(),
            "to": [email],
            "subject": "Welcome to AfriVate!",
            "html": f"<p>{message}</p>",
        }

        resend.Emails.send(params)
        logger.info("Welcome email sent to %s", email)
        return True

    except Exception as e:
        logger.error("Failed to send welcome email to %s: %s", email, e)
        raise self.retry(exc=e)
