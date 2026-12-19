import base64
import logging
import re
import threading
from email.mime.image import MIMEImage
from pathlib import Path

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


def _lockup_bytes():
    path = Path(__file__).resolve().parent / "email_assets" / "afrivate-lockup.png"
    if not path.is_file():
        logging.error("AfriVate lockup file is missing")
        return None
    return path.read_bytes()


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

            payload = {
                "from": header,
                "to": [recipient],
                "subject": subject,
                "html": html,
                "text": strip_tags(html),
            }
            logo = _lockup_bytes()
            if logo:
                payload["attachments"] = [{
                    "filename": "afrivate-lockup.png",
                    "content": base64.b64encode(logo).decode("ascii"),
                    "content_id": "afrivate-lockup",
                }]
            resend.Emails.send(payload)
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
        logo = _lockup_bytes()
        if logo:
            image = MIMEImage(logo)
            image.add_header("Content-ID", "<afrivate-lockup>")
            image.add_header("Content-Disposition", "inline", filename="afrivate-lockup.png")
            message.attach(image)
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


def render_branded_email(preheader, eyebrow, headline, lines, code=None, action_label=None, action_url=None, logo_src="cid:afrivate-lockup"):
    """Letterhead layout from the AfriVate brand book. The mark still has alt text if images are off."""
    site = (getattr(settings, "FRONTEND_URL", None) or "https://afrivate.africa").rstrip("/")
    paragraphs = "".join(
        "<p style=\"margin:0 0 16px;font-family:Arial,Helvetica,sans-serif;"
        "font-size:16px;line-height:1.6;color:#000000;\">"
        f"{escape(line)}</p>"
        for line in lines
    )
    code_block = ""
    if code:
        code_block = (
            "<table role=\"presentation\" width=\"100%\" cellpadding=\"0\" cellspacing=\"0\" "
            "style=\"margin:4px 0 20px;\">"
            "<tr><td align=\"center\" style=\"background:#F0E7F6;border:1px solid #EBDCEB;"
            "border-radius:14px;padding:20px 12px;\">"
            "<div class=\"otp-code\" style=\"font-family:Consolas,Courier New,monospace;font-size:32px;"
            "font-weight:700;letter-spacing:8px;color:#8D4087;\">"
            f"{escape(str(code))}</div>"
            "<div style=\"margin-top:8px;font-family:Arial,Helvetica,sans-serif;"
            "font-size:12px;letter-spacing:0.4px;color:#000000;\">Valid for 10 minutes</div>"
            "</td></tr></table>"
        )
    action_block = ""
    if action_label and action_url:
        action_block = (
            "<table role=\"presentation\" cellpadding=\"0\" cellspacing=\"0\" style=\"margin:8px 0 4px;\">"
            "<tr><td align=\"center\" bgcolor=\"#8D4087\" style=\"border-radius:14px;\">"
            f"<a href=\"{escape(action_url)}\" style=\"display:inline-block;padding:12px 22px;"
            "font-family:Arial,Helvetica,sans-serif;font-size:16px;font-weight:700;"
            f"color:#ffffff;text-decoration:none;\">{escape(action_label)}</a>"
            "</td></tr></table>"
        )
    # Fluid blocks wrap on a narrow screen even when a mail app drops the
    # stylesheet. The media query then stacks the letterhead cleanly.
    mobile_css = """
    <style type="text/css">
      @media only screen and (max-width: 520px) {
        .email-shell { width: 100% !important; }
        .email-pad { padding-left: 16px !important; padding-right: 16px !important; }
        .header-logo, .header-copy, .footer-col {
          display: block !important;
          width: 100% !important;
          max-width: 100% !important;
        }
        .header-copy {
          margin: 12px 0 0 0 !important;
          padding: 12px 0 0 0 !important;
          border-left: 0 !important;
          border-top: 3px solid #8D4087 !important;
        }
        .footer-col {
          border-left: 0 !important;
          padding: 0 0 12px 0 !important;
        }
        .footer-col-last { padding-bottom: 0 !important; }
        .otp-code { font-size: 28px !important; letter-spacing: 4px !important; }
      }
    </style>
    """
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(headline)}</title>
{mobile_css}
</head>
<body style="margin:0;padding:0;background:#F7F2F0;">
{mobile_css}
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:#F7F2F0;">{escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F7F2F0;">
  <tr>
    <td align="center" style="padding:28px 12px;">
      <table role="presentation" class="email-shell" width="100%" cellpadding="0" cellspacing="0" style="width:100%;max-width:560px;background:#ffffff;">
        <tr>
          <td class="email-pad" style="padding:22px 24px 16px;background:#ffffff;">
            <div class="header-logo" style="display:inline-block;vertical-align:middle;width:210px;max-width:100%;">
              <img src="{escape(logo_src)}" alt="AfriVate. Elevating Life in Africa." width="210" style="display:block;width:100%;max-width:210px;height:auto;border:0;">
            </div>
            <div class="header-copy" style="display:inline-block;vertical-align:middle;max-width:100%;box-sizing:border-box;margin-left:14px;padding:8px 0 8px 16px;border-left:3px solid #8D4087;font-family:Arial,Helvetica,sans-serif;color:#000000;">
              <div style="font-size:15px;font-weight:700;line-height:1.3;">AfriVate Technologies Ltd</div>
              <div style="margin-top:4px;font-size:13px;line-height:1.45;word-break:break-word;">support@afrivate.africa<br>afrivate.africa</div>
            </div>
          </td>
        </tr>
        <tr>
          <td style="height:8px;background:#8D4087;font-size:0;line-height:0;">&nbsp;</td>
        </tr>
        <tr>
          <td class="email-pad" style="padding:28px 28px 8px;">
            <div style="font-family:Arial,Helvetica,sans-serif;font-size:12px;font-weight:700;letter-spacing:1.1px;text-transform:uppercase;color:#8D4087;">{escape(eyebrow)}</div>
            <h1 style="margin:8px 0 16px;font-family:Arial,Helvetica,sans-serif;font-size:28px;line-height:1.25;font-weight:700;color:#000000;">{escape(headline)}</h1>
            {paragraphs}
            {code_block}
            {action_block}
          </td>
        </tr>
        <tr>
          <td class="email-pad" style="padding:4px 28px 24px;">
            <p style="margin:0;font-family:Arial,Helvetica,sans-serif;font-size:13px;line-height:1.5;color:#000000;">If you did not ask for this email, you can ignore it. Your account stays as it is.</p>
          </td>
        </tr>
        <tr>
          <td style="background:#8D4087;padding:16px 18px 18px;">
            <div class="footer-col" style="display:inline-block;vertical-align:top;width:100%;max-width:168px;box-sizing:border-box;padding:0 12px 0 0;font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:1.45;color:#ffffff;">
              <div style="font-weight:700;letter-spacing:0.4px;">HEAD OFFICE</div>
              AfriVate Technologies Ltd<br>Abuja, Nigeria
            </div>
            <div class="footer-col" style="display:inline-block;vertical-align:top;width:100%;max-width:176px;box-sizing:border-box;padding:0 12px;border-left:1px solid #ffffff;font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:1.45;color:#ffffff;word-break:break-word;">
              <div style="font-weight:700;letter-spacing:0.4px;">CONTACT</div>
              support@afrivate.africa
            </div>
            <div class="footer-col footer-col-last" style="display:inline-block;vertical-align:top;width:100%;max-width:140px;box-sizing:border-box;padding:0 0 0 12px;border-left:1px solid #ffffff;font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:1.45;color:#ffffff;">
              <div style="font-weight:700;letter-spacing:0.4px;">WEB</div>
              <a href="{escape(site)}" style="color:#ffffff;text-decoration:none;">afrivate.africa</a>
            </div>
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


def send_login_otp_email(email, otp, username="User"):
    """Send a passwordless sign-in code. Return True when it is accepted."""
    sent = deliver_html_email(
        "Your AfriVate sign-in code",
        email,
        render_branded_email(
            "Your AfriVate sign-in code is inside.",
            "Sign in",
            "Enter this code to sign in",
            [
                greeting_line(username),
                "Use this code to sign in to AfriVate. It expires in 10 minutes and works once.",
                "If you did not ask to sign in, you can ignore this email.",
            ],
            code=otp,
        ),
    )
    if sent:
        logging.info("Login OTP sent")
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
