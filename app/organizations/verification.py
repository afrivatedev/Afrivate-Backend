"""Organisation checks that must pass before a role can go public."""

from .models import Organization, OrganizationRepresentative


PUBLISH_BLOCKED_MESSAGE = (
    "Complete organisation verification before publishing an opportunity. "
    "You can still save a draft."
)


def _document_kind(document):
    return (getattr(document, "document_type", None) or "").lower()


def organisation_verification_complete(organization):
    """True when the Verification Center's six checks are all present.

    This matches the current checklist: a named organisation, at least one
    representative, community evidence that is not the CAC file, two verified
    representatives, a CAC document, and one verified representative.
    """
    if organization is None:
        return False
    if not (organization.name or "").strip():
        return False

    representatives = list(organization.representatives.all())
    documents = list(organization.documents.all())
    verified = [
        representative
        for representative in representatives
        if representative.verification_status
        == OrganizationRepresentative.VerificationStatus.VERIFIED
    ]
    has_cac = any("cac" in _document_kind(document) for document in documents)
    has_evidence = any(
        _document_kind(document) and "cac" not in _document_kind(document)
        for document in documents
    )
    return bool(
        representatives
        and has_evidence
        and len(verified) >= 2
        and has_cac
        and verified
    )


def user_can_publish_publicly(user):
    """The posting organisation must finish verification before a role is public."""
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    organization = (
        Organization.objects.filter(created_by=user)
        .prefetch_related("documents", "representatives")
        .first()
    )
    return organisation_verification_complete(organization)
