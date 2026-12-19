from django.urls import reverse

import logging
import re

from Authentication.utils import deliver_html_email, greeting_line, render_branded_email
from Afrivate.settings import ALLOWED_DOMAINS, BLACKLISTED_DOMAINS, BAD_PATTERNS

logger = logging.getLogger(__name__)


def send_waitlist_verification_email(request, token, email):
    """Send the waitlist verification link through the same mail path as account codes."""
    verification_url = request.build_absolute_uri(
        reverse('accounts:verify-email') + f'?token={token}'
    )
    logging.info("Waitlist verification link prepared")
    html = render_branded_email(
        "Confirm your email to join the AfriVate waitlist.",
        "Waitlist",
        "Verify your email",
        [
            "Hello,",
            "Thank you for joining the AfriVate waitlist.",
            "Use the button below to verify your email address. This link expires in 20 minutes.",
        ],
        action_label="Verify email",
        action_url=verification_url,
    )
    sent = deliver_html_email("Verify your AfriVate waitlist email", email, html)
    if sent:
        logging.info("Waitlist verification email sent")
    else:
        logger.error("Waitlist verification email was not sent")
    return sent


def send_welcome_email(email, name):
    """Send the waitlist welcome through the same mail path as account codes."""
    html = render_branded_email(
        "You are on the AfriVate waitlist.",
        "Waitlist",
        "Welcome to AfriVate",
        [
            greeting_line(name),
            "Thank you for joining the AfriVate Volunteer Module waitlist.",
            "You will be among the first to get access when the Volunteer Module launches. We will share updates, timelines, and next steps with you.",
            "We will be in touch soon.",
        ],
    )
    sent = deliver_html_email("Welcome to the AfriVate waitlist", email, html)
    if sent:
        logging.info("Waitlist welcome email sent")
    else:
        logger.error("Waitlist welcome email was not sent")
    return sent

def matches_bad_pattern(email: str) -> bool:
    return any(re.search(p, email.lower()) for p in BAD_PATTERNS)

def is_allowed_domain(domain: str) -> bool:
    return domain.lower() in ALLOWED_DOMAINS

def is_blacklisted_domain(domain: str) -> bool:
    return domain.lower() in BLACKLISTED_DOMAINS

