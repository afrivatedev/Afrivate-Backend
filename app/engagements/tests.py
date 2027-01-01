from unittest.mock import patch

from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from opportunities.models import Opportunity
from applications.models import Application
from engagements.models import EngagementRecord, Certificate
from django.urls import reverse
import uuid

User = get_user_model()

class EngagementTests(TestCase):
    def setUp(self):
        self.enabler = User.objects.create_user(
            username='org',
            email='org@example.com',
            password='password123',
            role='enabler',
            is_email_verified=True
        )
        self.pathfinder = User.objects.create_user(
            username='vol',
            email='vol@example.com',
            password='password123',
            role='pathfinder',
            is_email_verified=True
        )
        self.opportunity = Opportunity.objects.create(
            title='Test Opp',
            link='https://example.com/test',
            created_by=self.enabler,
            role_skill_tags=['Leadership']
        )
        self.application = Application.objects.create(
            user=self.pathfinder,
            opportunity=self.opportunity,
            status='pending'
        )
        self.client = APIClient()
        storage = patch(
            "cloudinary_storage.storage.RawMediaCloudinaryStorage.save",
            side_effect=OSError("storage unavailable in tests"),
        )
        storage.start()
        self.addCleanup(storage.stop)

    def test_enabler_records_engagement_for_volunteer_email(self):
        self.client.force_authenticate(user=self.enabler)
        response = self.client.post(
            '/api/engagements/engagements/record/',
            {
                'volunteer_email': 'vol@example.com',
                'role_title': 'Workshop facilitator',
                'total_hours': '4',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        record = EngagementRecord.objects.get(role_title='Workshop facilitator')
        self.assertEqual(record.volunteer, self.pathfinder)
        self.assertEqual(record.organization, self.enabler)
        self.assertEqual(record.status, 'in_progress')

    def test_record_rejects_unknown_volunteer_email(self):
        self.client.force_authenticate(user=self.enabler)
        response = self.client.post(
            '/api/engagements/engagements/record/',
            {'volunteer_email': 'missing@example.com', 'role_title': 'Workshop facilitator'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(EngagementRecord.objects.filter(role_title='Workshop facilitator').exists())

    def test_record_rejects_a_second_engagement_for_the_same_role(self):
        EngagementRecord.objects.create(
            volunteer=self.pathfinder,
            organization=self.enabler,
            opportunity=self.opportunity,
            role_title=self.opportunity.title,
            status='in_progress',
        )
        self.client.force_authenticate(user=self.enabler)
        response = self.client.post(
            '/api/engagements/engagements/record/',
            {
                'volunteer_email': 'vol@example.com',
                'role_title': 'Workshop facilitator',
                'opportunity': self.opportunity.id,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            EngagementRecord.objects.filter(volunteer=self.pathfinder, opportunity=self.opportunity).count(),
            1,
        )

    def test_pathfinder_cannot_record_an_engagement(self):
        self.client.force_authenticate(user=self.pathfinder)
        response = self.client.post(
            '/api/engagements/engagements/record/',
            {'volunteer_email': 'vol@example.com', 'role_title': 'Workshop facilitator'},
            format='json',
        )
        self.assertEqual(response.status_code, 403)

    def test_engagement_record_auto_creation(self):
        # Change status to accepted
        self.application.status = 'accepted'
        self.application.save()

        # Check if EngagementRecord was created
        self.assertTrue(EngagementRecord.objects.filter(volunteer=self.pathfinder, opportunity=self.opportunity).exists())
        record = EngagementRecord.objects.get(volunteer=self.pathfinder, opportunity=self.opportunity)
        self.assertEqual(record.status, 'in_progress')
        self.assertEqual(record.organization, self.enabler)

    def test_request_attestation(self):
        # Create record directly for API testing
        record = EngagementRecord.objects.create(
            volunteer=self.pathfinder,
            organization=self.enabler,
            opportunity=self.opportunity,
            role_title=self.opportunity.title,
            status='in_progress'
        )
        
        self.client.force_authenticate(user=self.pathfinder)
        url = f'/api/engagements/engagements/{record.id}/request_attestation/'
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        
        record.refresh_from_db()
        self.assertEqual(record.status, 'pending_attestation')

    def test_attest_engagement(self):
        record = EngagementRecord.objects.create(
            volunteer=self.pathfinder,
            organization=self.enabler,
            opportunity=self.opportunity,
            role_title=self.opportunity.title,
            status='pending_attestation'
        )
        
        self.client.force_authenticate(user=self.enabler)
        url = f'/api/engagements/engagements/{record.id}/attest/'
        response = self.client.post(url, {'attestation_notes': 'Great job'})
        self.assertEqual(response.status_code, 200)
        
        record.refresh_from_db()
        self.assertEqual(record.status, 'attested')
        self.assertEqual(record.attested_by_user, self.enabler)

    def test_generate_certificate(self):
        record = EngagementRecord.objects.create(
            volunteer=self.pathfinder,
            organization=self.enabler,
            opportunity=self.opportunity,
            role_title=self.opportunity.title,
            status='attested'
        )
        
        self.client.force_authenticate(user=self.pathfinder)
        url = f'/api/engagements/engagements/{record.id}/generate_certificate/'
        response = self.client.post(url)
        self.assertEqual(response.status_code, 200)
        
        self.assertTrue(Certificate.objects.filter(engagement_record=record).exists())

    def test_public_certificate_uses_profile_names_and_survives_missing_attestor(self):
        volunteer_extra = self.pathfinder.profile.pathfinder_extra
        volunteer_extra.first_name = "Ada"
        volunteer_extra.last_name = "Lovelace"
        volunteer_extra.gmail = "private@example.com"
        volunteer_extra.save()
        self.pathfinder.profile.phone_number = "08000000000"
        self.pathfinder.profile.address = "1 Private Street"
        self.pathfinder.profile.save()

        org_extra = self.enabler.profile.enabler_extra
        org_extra.name = "Ada Org"
        org_extra.save()

        record = EngagementRecord.objects.create(
            volunteer=self.pathfinder,
            organization=self.enabler,
            opportunity=self.opportunity,
            role_title=self.opportunity.title,
            status="attested",
            attested_by_user=None,
        )
        cert = Certificate.objects.create(engagement_record=record)

        response = self.client.get(f"/api/engagements/verify/{cert.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["volunteer_name"], "Ada Lovelace")
        self.assertEqual(response.data["organization_name"], "Ada Org")
        self.assertEqual(response.data["attested_by_name"], "")
        self.assertNotIn("gmail", response.data)
        self.assertNotIn("phone_number", response.data)
        self.assertNotIn("address", response.data)
        self.assertNotIn("private@example.com", str(response.data))

        pdf = self.client.get(f"/api/engagements/verify/{cert.id}/pdf/")
        self.assertEqual(pdf.status_code, 200)
        self.assertIn("application/pdf", pdf["Content-Type"])
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_engagement_list_uses_display_names_and_opportunity_title(self):
        volunteer_extra = self.pathfinder.profile.pathfinder_extra
        volunteer_extra.first_name = "Ada"
        volunteer_extra.last_name = "Okeke"
        volunteer_extra.save()
        org_extra = self.enabler.profile.enabler_extra
        org_extra.name = "Lagos Food Bank"
        org_extra.save()

        record = EngagementRecord.objects.create(
            volunteer=self.pathfinder,
            organization=self.enabler,
            opportunity=self.opportunity,
            role_title="",
            status="in_progress",
        )

        self.client.force_authenticate(user=self.pathfinder)
        response = self.client.get("/api/engagements/engagements/")
        self.assertEqual(response.status_code, 200)
        rows = response.data["results"] if isinstance(response.data, dict) else response.data
        match = next(item for item in rows if str(item["id"]) == str(record.id))
        self.assertEqual(match["volunteer_name"], "Ada Okeke")
        self.assertEqual(match["organization_name"], "Lagos Food Bank")
        self.assertEqual(match["opportunity_title"], "Test Opp")
        self.assertEqual(match["role_title"], "Test Opp")
