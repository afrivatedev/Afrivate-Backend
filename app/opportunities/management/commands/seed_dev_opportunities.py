"""
Idempotent seed of volunteer opportunities for local/dev testing.

Usage (from app/):
  python manage.py seed_dev_opportunities
  python manage.py seed_dev_opportunities --enabler-email=afrivatehr+enablertest@gmail.com
  python manage.py seed_dev_opportunities --clear-seed-only

Safe to re-run: opportunities are keyed by their unique (title, link) pairs.
Does not delete non-seed data unless --clear-seed-only is passed (seed links only).
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from opportunities.models import Opportunity

User = get_user_model()

SEED_LINK_PREFIX = "https://afrivate.africa/seed/opportunities/"
DEFAULT_ENABLER_EMAIL = "seed.enabler@afrivate.africa"
DEFAULT_ENABLER_USERNAME = "seed_enabler_org"
SEED_DISPLAY_NAME = "AfriVate Seed Organization"

SEED_OPPORTUNITIES = [
    {
        "title": "Community Design Workshop Facilitator",
        "opportunity_type": Opportunity.Category.VOLUNTEERING,
        "description": (
            "Facilitate weekend design thinking workshops for youth groups in Lagos. "
            "Help participants sketch service ideas and present a short pitch."
        ),
        "slug": "design-workshop-facilitator",
        "role_skill_tags": ["Design", "Facilitation", "Communication"],
        "target_applicants": 12,
    },
    {
        "title": "Coastal Cleanup Weekend Lead",
        "opportunity_type": Opportunity.Category.VOLUNTEERING,
        "description": (
            "Lead a Saturday coastal cleanup drive: brief volunteers, coordinate logistics, "
            "and report collected waste volumes."
        ),
        "slug": "coastal-cleanup-lead",
        "role_skill_tags": ["Environment", "Leadership", "Teamwork"],
        "target_applicants": 20,
    },
    {
        "title": "Digital Literacy Mentorship (8 weeks)",
        "opportunity_type": Opportunity.Category.MENTORSHIP,
        "description": (
            "Mentor secondary-school students on basic digital literacy: email, "
            "spreadsheets, and safe online habits. One remote session per week."
        ),
        "slug": "digital-literacy-mentorship",
        "role_skill_tags": ["Mentorship", "Education", "Technology"],
        "target_applicants": 8,
    },
    {
        "title": "Open Source Documentation Internship",
        "opportunity_type": Opportunity.Category.INTERNSHIP,
        "description": (
            "Improve README and contributor docs for a civic open-source project. "
            "Remote-friendly; portfolio-ready writing samples welcome."
        ),
        "slug": "oss-docs-internship",
        "role_skill_tags": ["Writing", "Open Source", "Documentation"],
        "target_applicants": 4,
    },
    {
        "title": "Public Health Outreach Fellowship",
        "opportunity_type": Opportunity.Category.FELLOWSHIP,
        "description": (
            "Support a 3-month community health awareness campaign: door-to-door "
            "visits, clinic liaison, and simple data collection."
        ),
        "slug": "public-health-fellowship",
        "role_skill_tags": ["Health", "Community", "Research"],
        "target_applicants": 6,
    },
    {
        "title": "After-School STEM Club Volunteer",
        "opportunity_type": Opportunity.Category.VOLUNTEERING,
        "description": (
            "Run hands-on STEM club sessions twice a week. Materials provided; "
            "prior tutoring experience is helpful but not required."
        ),
        "slug": "stem-club-volunteer",
        "role_skill_tags": ["STEM", "Teaching", "Youth"],
        "target_applicants": 10,
    },
]


class Command(BaseCommand):
    help = "Seed idempotent volunteer opportunities for local/dev testing."

    def add_arguments(self, parser):
        parser.add_argument(
            "--enabler-email",
            default=DEFAULT_ENABLER_EMAIL,
            help="Enabler account that will own the seeded opportunities.",
        )
        parser.add_argument(
            "--password",
            default="SeedPass123!",
            help="Password used only when creating a new seed enabler user.",
        )
        parser.add_argument(
            "--clear-seed-only",
            action="store_true",
            help="Delete opportunities whose link starts with the seed prefix, then exit.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["clear_seed_only"]:
            deleted, _ = Opportunity.objects.filter(
                link__startswith=SEED_LINK_PREFIX
            ).delete()
            self.stdout.write(self.style.WARNING(f"Deleted {deleted} seed opportunities."))
            return

        enabler = self._get_or_create_enabler(
            email=options["enabler_email"],
            password=options["password"],
        )
        self._ensure_display_name(enabler)

        created = 0
        skipped = 0
        for item in SEED_OPPORTUNITIES:
            link = f"{SEED_LINK_PREFIX}{item['slug']}"
            existing = Opportunity.objects.filter(title=item["title"], link=link).first()
            if existing:
                skipped += 1
                continue
            Opportunity.objects.create(
                created_by=enabler,
                title=item["title"],
                opportunity_type=item["opportunity_type"],
                description=item["description"],
                link=link,
                is_open=True,
                target_applicants=item.get("target_applicants"),
                role_skill_tags=item.get("role_skill_tags") or [],
            )
            created += 1

        total_open = Opportunity.objects.filter(is_open=True).count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete. created={created} skipped={skipped} "
                f"open_opportunities={total_open} owner={enabler.email}"
            )
        )

    def _get_or_create_enabler(self, email, password):
        user = User.objects.filter(email__iexact=email).first()
        if user:
            if user.role != "enabler":
                raise CommandError(
                    f"User {email} exists with role={user.role}; expected enabler."
                )
            if not user.is_email_verified:
                user.is_email_verified = True
                user.save(update_fields=["is_email_verified"])
            return user

        # Prefer a stable username; fall back if taken.
        username = DEFAULT_ENABLER_USERNAME
        if User.objects.filter(username=username).exists():
            username = f"seed_enabler_{User.objects.count()}"

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            role="enabler",
            is_email_verified=True,
        )
        self.stdout.write(
            self.style.WARNING(
                f"Created seed enabler {email}. Change the password if the account will stay."
            )
        )
        return user

    def _ensure_display_name(self, user):
        """Listings show the profile name. Replace the raw seed username when that is all we have."""
        from organizations.models import Organization
        from profiles.models import EnablerProfileExtra, Profile

        profile, _ = Profile.objects.get_or_create(user=user)
        extra, _ = EnablerProfileExtra.objects.get_or_create(
            profile=profile, defaults={"name": SEED_DISPLAY_NAME}
        )
        if extra.name in ("", user.username, DEFAULT_ENABLER_USERNAME):
            extra.name = SEED_DISPLAY_NAME
            extra.save(update_fields=["name"])
        Organization.objects.filter(
            created_by=user, name__in=["", user.username, DEFAULT_ENABLER_USERNAME]
        ).update(name=SEED_DISPLAY_NAME)
