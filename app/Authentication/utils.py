import logging
import re
import threading

import resend
from django.conf import settings
from django.db import transaction
from django.utils.html import escape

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
            from django.utils.html import strip_tags

            resend.Emails.send({
                "from": header,
                "to": [recipient],
                "subject": subject,
                "html": html,
                "text": strip_tags(html),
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


def render_branded_email(preheader, eyebrow, headline, lines, code=None, action_label=None, action_url=None):
    """Table layout in AfriVate purple. Works with images turned off."""
    site = (getattr(settings, "FRONTEND_URL", None) or "https://afrivate.africa").rstrip("/")
    paragraphs = "".join(
        "<p style=\"margin:0 0 16px;font-family:Segoe UI,Helvetica,Arial,sans-serif;"
        "font-size:16px;line-height:1.6;color:#2A2033;\">"
        f"{escape(line)}</p>"
        for line in lines
    )
    code_block = ""
    if code:
        code_block = (
            "<table role=\"presentation\" width=\"100%\" cellpadding=\"0\" cellspacing=\"0\" "
            "style=\"margin:4px 0 20px;\">"
            "<tr><td align=\"center\" style=\"background:#F6EEFB;border:1px solid #E4D0F5;"
            "border-radius:12px;padding:20px 12px;\">"
            "<div style=\"font-family:Consolas,Courier New,monospace;font-size:32px;"
            "font-weight:700;letter-spacing:8px;color:#6A00B1;\">"
            f"{escape(str(code))}</div>"
            "<div style=\"margin-top:8px;font-family:Segoe UI,Helvetica,Arial,sans-serif;"
            "font-size:12px;letter-spacing:0.4px;color:#6B5A78;\">Valid for 10 minutes</div>"
            "</td></tr></table>"
        )
    action_block = ""
    if action_label and action_url:
        action_block = (
            "<table role=\"presentation\" cellpadding=\"0\" cellspacing=\"0\" style=\"margin:8px 0 4px;\">"
            "<tr><td align=\"center\" bgcolor=\"#6A00B1\" style=\"border-radius:999px;\">"
            f"<a href=\"{escape(action_url)}\" style=\"display:inline-block;padding:12px 24px;"
            "font-family:Segoe UI,Helvetica,Arial,sans-serif;font-size:15px;font-weight:600;"
            f"color:#ffffff;text-decoration:none;\">{escape(action_label)}</a>"
            "</td></tr></table>"
        )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(headline)}</title>
</head>
<body style="margin:0;padding:0;background:#F7F2FB;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:#F7F2FB;">{escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F7F2FB;">
  <tr>
    <td align="center" style="padding:32px 16px;">
      <table role="presentation" width="560" cellpadding="0" cellspacing="0" style="width:100%;max-width:560px;background:#ffffff;border-radius:18px;overflow:hidden;">
        <tr>
          <td style="background:#6A00B1;padding:28px 32px 22px;">
            <div style="font-family:Georgia,'Times New Roman',serif;font-size:30px;line-height:1;color:#ffffff;">AfriVate</div>
            <div style="margin-top:8px;font-family:Segoe UI,Helvetica,Arial,sans-serif;font-size:12px;letter-spacing:1.6px;text-transform:uppercase;color:#F3E6FF;">Volunteering across Africa</div>
          </td>
        </tr>
        <tr>
          <td style="height:4px;background:#8D4087;font-size:0;line-height:0;">&nbsp;</td>
        </tr>
        <tr>
          <td style="padding:32px 32px 8px;">
            <div style="font-family:Segoe UI,Helvetica,Arial,sans-serif;font-size:12px;font-weight:700;letter-spacing:1.2px;text-transform:uppercase;color:#6A00B1;">{escape(eyebrow)}</div>
            <h1 style="margin:8px 0 18px;font-family:Georgia,'Times New Roman',serif;font-size:28px;line-height:1.25;font-weight:600;color:#1C1224;">{escape(headline)}</h1>
            {paragraphs}
            {code_block}
            {action_block}
          </td>
        </tr>
        <tr>
          <td style="padding:8px 32px 28px;">
            <p style="margin:0;font-family:Segoe UI,Helvetica,Arial,sans-serif;font-size:13px;line-height:1.5;color:#6B5A78;">If you did not ask for this email, you can ignore it. Your account stays as it is.</p>
          </td>
        </tr>
        <tr>
          <td style="padding:20px 32px 24px;background:#FAF7FC;">
            <p style="margin:0 0 6px;font-family:Segoe UI,Helvetica,Arial,sans-serif;font-size:13px;font-weight:700;color:#6A00B1;">AfriVate</p>
            <p style="margin:0 0 10px;font-family:Segoe UI,Helvetica,Arial,sans-serif;font-size:12px;line-height:1.5;color:#6B5A78;">413 The Fusion, Olusegun Obasanjo Way, Wuye, Abuja<br>support@afrivate.africa</p>
            <p style="margin:0;font-family:Segoe UI,Helvetica,Arial,sans-serif;font-size:12px;line-height:1.6;">
              <a href="{escape(site)}" style="color:#6A00B1;text-decoration:none;">Open AfriVate</a>
              <span style="color:#CDBFD6;"> &nbsp;·&nbsp; </span>
              <a href="https://x.com/Afrivate" style="color:#6B5A78;text-decoration:none;">X</a>
              <span style="color:#CDBFD6;"> &nbsp;·&nbsp; </span>
              <a href="https://www.instagram.com/afrivate_/" style="color:#6B5A78;text-decoration:none;">Instagram</a>
              <span style="color:#CDBFD6;"> &nbsp;·&nbsp; </span>
              <a href="https://www.linkedin.com/company/afrivate/" style="color:#6B5A78;text-decoration:none;">LinkedIn</a>
            </p>
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
</body>
</html>"""


def send_signup_otp_email(email, otp, username="User"):
    """Send OTP email for new user registration. Return True when it is accepted."""
    sent = deliver_html_email(
        "Verify your AfriVate account",
        email,
        render_branded_email(
            "Your AfriVate verification code is inside.",
            "Account verification",
            "Confirm your email",
            [
                greeting_line(username),
                "Welcome to AfriVate. Enter this code to finish creating your account.",
            ],
            code=otp,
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
        render_branded_email(
            "Your AfriVate password reset code is inside.",
            "Password reset",
            "Choose a new password",
            [
                greeting_line(username),
                "Use this code to set a new password for your AfriVate account.",
            ],
            code=otp,
        ),
    )
    if sent:
        logging.info("Password reset OTP sent")
    return sent


def send_welcome_email(email, name="User"):
    """Send welcome email after email is verified. Return True when it is accepted."""
    site = (getattr(settings, "FRONTEND_URL", None) or "https://afrivate.africa").rstrip("/")
    sent = deliver_html_email(
        "Welcome to AfriVate",
        email,
        render_branded_email(
            "Your AfriVate email is verified.",
            "You're in",
            "Welcome to AfriVate",
            [
                greeting_line(name),
                "Your email is verified. Sign in to find opportunities and build your record.",
            ],
            action_label="Open AfriVate",
            action_url=site,
        ),
    )
    if sent:
        logging.info("Welcome email sent")
    return sent
