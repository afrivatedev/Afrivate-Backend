"""Build a certificate PDF without calling out to another service."""
import html
import logging
from io import BytesIO

from django.core.files.base import ContentFile
from xhtml2pdf import pisa

from .serializers import _public_person_name

logger = logging.getLogger(__name__)


def build_certificate_pdf(cert):
    record = cert.engagement_record
    volunteer = html.escape(_public_person_name(record.volunteer) or "Volunteer")
    organization = html.escape(_public_person_name(record.organization) or "Organisation")
    role = html.escape(record.role_title or "Volunteer role")
    if record.total_hours is None:
        hours = "Hours not recorded"
    else:
        hours = html.escape(f"{record.total_hours} hours")
    start = record.start_date.isoformat() if record.start_date else ""
    end = record.end_date.isoformat() if record.end_date else ""
    period = html.escape(" to ".join(part for part in (start, end) if part) or "Dates not recorded")
    verify = html.escape(cert.verification_page_url or "")
    cert_id = html.escape(str(cert.id))
    markup = f"""<!DOCTYPE html>
<html>
<body>
  <div style="border: 8px solid #651F5F; padding: 36px; font-family: Helvetica, sans-serif;">
    <p style="color: #8D4087; letter-spacing: 2px; font-size: 12px;">AFRIVATE</p>
    <h1 style="color: #651F5F; font-size: 28px;">Certificate of engagement</h1>
    <p style="font-size: 16px;">This confirms that <strong>{volunteer}</strong> completed
    <strong>{role}</strong> with <strong>{organization}</strong>.</p>
    <p>{period}. {hours}.</p>
    <p style="font-size: 11px; color: #444;">Certificate {cert_id}</p>
    <p style="font-size: 11px; color: #444;">{verify}</p>
  </div>
</body>
</html>"""
    buffer = BytesIO()
    result = pisa.CreatePDF(markup, dest=buffer, encoding="utf-8")
    if result.err:
        raise RuntimeError("Certificate PDF could not be created.")
    pdf_bytes = buffer.getvalue()
    if not pdf_bytes.startswith(b"%PDF"):
        raise RuntimeError("Certificate PDF could not be created.")
    return pdf_bytes


def store_certificate_pdf(cert):
    """Save the PDF when storage is available. Always return the bytes."""
    pdf_bytes = build_certificate_pdf(cert)
    try:
        cert.pdf_file.save(f"{cert.id}.pdf", ContentFile(pdf_bytes), save=True)
    except Exception:
        logger.exception("Certificate %s was created but the PDF file could not be stored.", cert.id)
    return pdf_bytes
