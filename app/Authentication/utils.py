import logging
import re
import threading

import resend
from django.conf import settings
from django.db import transaction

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


# afrivate.org expired on 3 Dec 2026. Resend rejects every message sent from it.
_EXPIRED_FROM_DOMAINS = {"afrivate.org", "www.afrivate.org"}


def _mailbox(raw):
    raw = (raw or "").strip()
    if "<" in raw and raw.endswith(">"):
        return raw[raw.rfind("<") + 1:-1].strip()
    return raw


def delivery_from():
    """Return (From header, whether Resend can send it).

    A missing or expired From domain cannot go through Resend. The SMTP
    mailbox is used instead, so a code can still leave the server.
    """
    configured = _mailbox(getattr(settings, "DEFAULT_FROM_EMAIL", None))
    domain = configured.rsplit("@", 1)[-1].lower() if "@" in configured else ""
    if domain and domain not in _EXPIRED_FROM_DOMAINS:
        return f"AfriVate <{configured}>", True
    smtp_user = _mailbox(getattr(settings, "EMAIL_HOST_USER", None))
    if "@" in smtp_user:
        return f"AfriVate <{smtp_user}>", False
    return None, False


def formatted_from():
    header, _use_resend = delivery_from()
    return header


def deliver_html_email(subject, recipient, html):
    """Send one transactional message. Return True only when a provider accepts it."""
    header, use_resend = delivery_from()
    if not header or not recipient:
        logging.error("No usable From address for transactional email")
        return False

    if use_resend and getattr(settings, "RESEND_API_KEY", None):
        try:
            resend.api_key = settings.RESEND_API_KEY
            resend.Emails.send({
                "from": header,
                "to": [recipient],
                "subject": subject,
                "html": html,
            })
            return True
        except Exception:
            logging.exception("Resend refused the message")

    if not (settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD):
        logging.error("SMTP mailbox is not configured, so the message was not sent")
        return False

    try:
        from django.core.mail import EmailMultiAlternatives, get_connection
        from django.utils.html import strip_tags

        connection = get_connection(timeout=20)
        message = EmailMultiAlternatives(
            subject,
            strip_tags(html),
            header,
            [recipient],
            connection=connection,
        )
        message.attach_alternative(html, "text/html")
        return message.send(fail_silently=False) > 0
    except Exception:
        logging.exception("SMTP email failed")
        return False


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


def send_signup_otp_email(email, otp, username="User"):
    """Send OTP email for new user registration. Return True when it is accepted."""
    sent = deliver_html_email(
        "Verify your AfriVate account",
        email,
        _html_paragraphs(
            greeting_line(username),
            "Welcome to AfriVate.",
            f"Your verification code is: {otp}",
            "This code is valid for 10 minutes.",
            "If you did not create an account, you can ignore this email.",
        ),
    )
    if sent:
        logging.info("Signup OTP sent")
    return sent


def sendotp_via_email(email, otp, username="User"):
    """Send a password-reset code. Return True when it is accepted."""
    sent = deliver_html_email(
        "Password reset code - AfriVate",
        email,
        _html_paragraphs(
            greeting_line(username),
            "You requested a password reset.",
            f"Your code is: {otp}",
            "This code expires in 10 minutes.",
            "If you did not request this, you can ignore this email.",
        ),
    )
    if sent:
        logging.info("Password reset OTP sent")
    return sent


def send_welcome_email(email, name="User"):
    """Send welcome email after email is verified. Return True when it is accepted."""
    sent = deliver_html_email(
        "Welcome to AfriVate",
        email,
        _html_paragraphs(
            greeting_line(name),
            "Your email has been verified. Welcome to AfriVate.",
        ),
    )
    if sent:
        logging.info("Welcome email sent")
    return sent
