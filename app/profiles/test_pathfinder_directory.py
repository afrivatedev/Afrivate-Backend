"""Enablers can list volunteers for recommendations without their contact details."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from profiles.models import PathfinderSkill

DIRECTORY_URL = reverse("profiles:pathfinder-directory")


def create_user(username, email, role):
    user = get_user_model().objects.create_user(
        email=email,
        username=username,
        password="Testpass123!",
        role=role,
    )
    user.is_email_verified = True
    user.save(update_fields=["is_email_verified"])
    return user


class PathfinderDirectoryTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.enabler = create_user("enabler", "enabler@example.com", "enabler")
        self.volunteer = create_user("ada", "ada@example.com", "pathfinder")
        extra = self.volunteer.profile.pathfinder_extra
        extra.first_name = "Ada"
        extra.last_name = "Lovelace"
        extra.title = "STEM tutor"
        extra.about = "Runs after-school science clubs."
        extra.gmail = "ada@example.com"
        extra.save()
        self.volunteer.profile.contact_email = "ada@example.com"
        self.volunteer.profile.phone_number = "08000000000"
        self.volunteer.profile.address = "12 Private Street"
        self.volunteer.profile.save()
        PathfinderSkill.objects.create(pathfinder=extra, name="Teaching")

    def test_verified_enabler_sees_profile_without_contact_details(self):
        self.client.force_authenticate(user=self.enabler)
        response = self.client.get(DIRECTORY_URL)
        self.assertEqual(response.status_code, 200)
        row = response.data["results"][0]
        self.assertEqual(row["user_id"], self.volunteer.id)
        self.assertEqual(row["first_name"], "Ada")
        self.assertEqual(row["skills"][0]["name"], "Teaching")
        self.assertNotIn("gmail", row)
        self.assertNotIn("contact_email", row["base_details"])
        self.assertNotIn("phone_number", row["base_details"])
        self.assertNotIn("address", row["base_details"])

    def test_volunteer_cannot_list_the_directory(self):
        self.client.force_authenticate(user=self.volunteer)
        response = self.client.get(DIRECTORY_URL)
        self.assertEqual(response.status_code, 403)

    def test_anonymous_cannot_list_the_directory(self):
        response = self.client.get(DIRECTORY_URL)
        self.assertEqual(response.status_code, 401)

    def test_blank_profile_is_left_out(self):
        blank = create_user("blank", "blank@example.com", "pathfinder")
        self.client.force_authenticate(user=self.enabler)
        response = self.client.get(DIRECTORY_URL)
        ids = [row["user_id"] for row in response.data["results"]]
        self.assertIn(self.volunteer.id, ids)
        self.assertNotIn(blank.id, ids)
