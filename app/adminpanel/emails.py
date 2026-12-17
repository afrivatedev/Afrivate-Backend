"""Email side of the dual-channel admin messaging (PRD 6.3.3 / 6.6.1):
full email to the registered address; the in-app brief is created by the views.
Follows the same Resend + Celery pattern as Authentication.utils."""

import logging

from celery import shared_task

from Authentication.utils import deliver_html_email, render_branded_email

CHUNK_LOG_EVERY = 50


def queue_email(task, *args):
    """Queue a Celery email task, tolerating a down/unreachable broker.

    The in-app half of dual-channel messaging must not be lost because the
    email broker is offline (e.g. local dev without Redis) — callers create
    notifications regardless and use the return value to report email status.
    """
    try:
        task.delay(*args)
        return True
    except Exception as e:
        logging.error(f"Email queue unavailable, email not sent: {e}")
        return False


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_admin_email(self, email, subject, body):
    """Single-recipient email from the admin dashboard."""
    try:
        html = render_branded_email(
            subject,
            "A message from AfriVate",
            subject,
            body.splitlines() or [body],
        )
        if not deliver_html_email(subject, email, html):
            raise RuntimeError("email was not accepted")
        logging.info("Admin message accepted")
        return True
    except Exception as e:
        logging.error(f"Failed to send admin message: {e}")
        raise self.retry(exc=e)


@shared_task(bind=True, max_retries=1, default_retry_delay=120)
def send_bulk_admin_email(self, emails, subject, body):
    """Broadcast/segment fan-out in one task; failures on individual
    addresses are logged and skipped so one bad address can't stall a batch."""
    sent = 0
    for i, email in enumerate(emails):
        try:
            html = render_branded_email(
                subject,
                "A message from AfriVate",
                subject,
                body.splitlines() or [body],
            )
            if deliver_html_email(subject, email, html):
                sent += 1
            else:
                logging.error("Broadcast: provider did not accept a message")
        except Exception:
            logging.exception("Broadcast: failed to send one message")
        if (i + 1) % CHUNK_LOG_EVERY == 0:
            logging.info(f"Broadcast progress: {i + 1}/{len(emails)}")
    logging.info(f"Broadcast complete: {sent}/{len(emails)} delivered")
    return sent
