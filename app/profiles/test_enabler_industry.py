from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from profiles.models import EnablerProfileExtra, Profile

ENABLER_PROFILE_URL = reverse("profiles:enabler-profile")
User = get_user_model()


class EnablerIndustryFieldTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="enabler@example.com",
            username="enabler1",
            password="Testpass123!",
            role="enabler",
            is_email_verified=True,
        )
        self.client.force_authenticate(user=self.user)
        # Signals create Profile + EnablerProfileExtra on user save; reuse them.
        profile, _ = Profile.objects.get_or_create(
            user=self.user,
            defaults={"contact_email": "enabler@example.com"},
        )
        if not profile.contact_email:
            profile.contact_email = "enabler@example.com"
            profile.save(update_fields=["contact_email"])
        EnablerProfileExtra.objects.update_or_create(
            profile=profile,
            defaults={"name": "Org Co"},
        )

    def test_industry_persists_on_patch(self):
        resp = self.client.patch(
            ENABLER_PROFILE_URL,
            {"industry": "Education", "name": "Org Co"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data.get("industry"), "Education")

        again = self.client.get(ENABLER_PROFILE_URL)
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.data.get("industry"), "Education")

        extra = EnablerProfileExtra.objects.get(profile__user=self.user)
        self.assertEqual(extra.industry, "Education")
