from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from rest_framework.test import APIClient

from organizations.models import Organization, OrganizationDocument, OrganizationRepresentative
from user_database.models import CustomUser
from .models import Opportunity

from datetime import timedelta


TEST_CACHES = {
    'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'},
}


def mock_org_document_storage(test_case):
    storage = patch(
        'organizations.storage.PrivateRawMediaCloudinaryStorage.save',
        return_value='org-docs/fake.pdf',
    )
    storage.start()
    test_case.addCleanup(storage.stop)


def make_verified_organisation(user, name='Verified Org'):
    organization = Organization.objects.create(
        name=name,
        organization_type='ngo',
        country='Nigeria',
        created_by=user,
    )
    OrganizationDocument.objects.create(
        organization=organization,
        document_type=OrganizationDocument.DocumentType.CAC_CERTIFICATE,
        file=SimpleUploadedFile('cac.pdf', b'fake pdf'),
    )
    OrganizationDocument.objects.create(
        organization=organization,
        document_type=OrganizationDocument.DocumentType.LETTERHEAD,
        file=SimpleUploadedFile('letterhead.pdf', b'fake pdf'),
    )
    for index, full_name in enumerate(('Rep One', 'Rep Two')):
        representative_user = CustomUser.objects.create_user(
            username=f'{user.username}-rep{index}',
            email=f'{user.username}-rep{index}@example.com',
            password='Pass123!',
            role='enabler',
            is_email_verified=True,
        )
        OrganizationRepresentative.objects.create(
            organization=organization,
            user=representative_user,
            full_name=full_name,
            role_title='Coordinator',
            work_email=f'rep{index}@example.com',
            phone_number='+2348000000000',
            social_media_url='https://linkedin.com/in/example',
            verification_status=OrganizationRepresentative.VerificationStatus.VERIFIED,
        )
    return organization


@override_settings(CACHES=TEST_CACHES)
class OpportunityEditWindowTests(TestCase):
    """Content edits are locked 12 hours after posting, but is_open
    (close/reopen) stays editable at any age."""

    def setUp(self):
        self.client = APIClient()
        self.enabler = CustomUser.objects.create_user(
            username='org', email='org@example.com',
            password='Pass123!', role='enabler',
            is_email_verified=True,
        )
        self.client.force_authenticate(user=self.enabler)
        mock_org_document_storage(self)
        make_verified_organisation(self.enabler)
        self.opportunity = Opportunity.objects.create(
            title='Community Manager',
            opportunity_type='volunteering',
            description='Help us grow.',
            link='https://example.org/apply',
            created_by=self.enabler,
        )
        self.url = reverse('opportunity-detail', kwargs={'pk': self.opportunity.pk})

    def _age_opportunity(self, hours):
        when = timezone.now() - timedelta(hours=hours)
        Opportunity.objects.filter(pk=self.opportunity.pk).update(
            posted_at=when,
            published_at=when,
        )
        self.opportunity.refresh_from_db()

    def test_content_edit_allowed_within_window(self):
        response = self.client.patch(self.url, {'title': 'Senior Community Manager'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.opportunity.refresh_from_db()
        self.assertEqual(self.opportunity.title, 'Senior Community Manager')

    def test_content_edit_blocked_after_window(self):
        self._age_opportunity(hours=13)
        response = self.client.patch(self.url, {'title': 'Sneaky New Title'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.opportunity.refresh_from_db()
        self.assertEqual(self.opportunity.title, 'Community Manager')

    def test_close_and_reopen_allowed_after_window(self):
        self._age_opportunity(hours=13)

        close = self.client.patch(self.url, {'is_open': False}, format='json')
        self.assertEqual(close.status_code, 200)
        self.opportunity.refresh_from_db()
        self.assertFalse(self.opportunity.is_open)

        reopen = self.client.patch(self.url, {'is_open': True}, format='json')
        self.assertEqual(reopen.status_code, 200)
        self.opportunity.refresh_from_db()
        self.assertTrue(self.opportunity.is_open)

    def test_unchanged_content_with_is_open_toggle_allowed_after_window(self):
        """A PATCH that resends identical content alongside an is_open toggle
        must not be blocked — only actual content changes are."""
        self._age_opportunity(hours=13)
        response = self.client.patch(self.url, {
            'title': self.opportunity.title,
            'is_open': False,
        }, format='json')
        self.assertEqual(response.status_code, 200)

    def test_target_applicants_optional_on_create(self):
        list_url = reverse('opportunity-list')
        with_target = self.client.post(list_url, {
            'title': 'Designer', 'opportunity_type': 'contract',
            'description': 'Design things.', 'link': 'https://example.org/designer',
            'target_applicants': 25,
        }, format='json')
        self.assertEqual(with_target.status_code, 201)
        self.assertEqual(with_target.data['target_applicants'], 25)
        self.assertEqual(with_target.data['applications_count'], 0)

        without_target = self.client.post(list_url, {
            'title': 'Writer', 'opportunity_type': 'contract',
            'description': 'Write things.', 'link': 'https://example.org/writer',
        }, format='json')
        self.assertEqual(without_target.status_code, 201)
        self.assertIsNone(without_target.data['target_applicants'])

    def test_content_change_smuggled_with_is_open_blocked_after_window(self):
        self._age_opportunity(hours=13)
        response = self.client.patch(self.url, {
            'description': 'Totally new description',
            'is_open': False,
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.opportunity.refresh_from_db()
        self.assertEqual(self.opportunity.description, 'Help us grow.')

    def test_closing_then_editing_stays_locked_after_window(self):
        self._age_opportunity(hours=13)
        close = self.client.patch(self.url, {'is_open': False}, format='json')
        self.assertEqual(close.status_code, 200)
        edit = self.client.patch(self.url, {'description': 'Edited after closing'}, format='json')
        self.assertEqual(edit.status_code, 400)
        self.opportunity.refresh_from_db()
        self.assertEqual(self.opportunity.description, 'Help us grow.')

    def test_unpublished_draft_stays_editable_after_12_hours(self):
        draft = Opportunity.objects.create(
            title='Draft role',
            opportunity_type='volunteering',
            description='Still a draft.',
            link='https://example.org/draft',
            created_by=self.enabler,
            is_open=False,
        )
        when = timezone.now() - timedelta(hours=13)
        Opportunity.objects.filter(pk=draft.pk).update(posted_at=when, published_at=None)
        url = reverse('opportunity-detail', kwargs={'pk': draft.pk})
        response = self.client.patch(url, {'description': 'Draft updated later.'}, format='json')
        self.assertEqual(response.status_code, 200)
        draft.refresh_from_db()
        self.assertEqual(draft.description, 'Draft updated later.')
        self.assertIsNone(draft.published_at)


@override_settings(CACHES=TEST_CACHES)
class OpportunityPublishVerificationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.enabler = CustomUser.objects.create_user(
            username='pending-org', email='pending-org@example.com',
            password='Pass123!', role='enabler',
            is_email_verified=True,
        )
        self.client.force_authenticate(user=self.enabler)
        mock_org_document_storage(self)
        self.list_url = reverse('opportunity-list')

    def test_unverified_organisation_can_save_a_draft(self):
        response = self.client.post(self.list_url, {
            'title': 'Draft role',
            'opportunity_type': 'volunteering',
            'description': 'Hidden until verification.',
            'link': 'https://example.org/draft-role',
            'is_open': False,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertFalse(response.data['is_open'])

    def test_unverified_organisation_cannot_publish(self):
        response = self.client.post(self.list_url, {
            'title': 'Public role',
            'opportunity_type': 'volunteering',
            'description': 'Should stay private.',
            'link': 'https://example.org/public-role',
            'is_open': True,
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Opportunity.objects.filter(title='Public role').exists())

    def test_unverified_organisation_cannot_reopen_a_draft(self):
        draft = Opportunity.objects.create(
            title='Hidden role',
            opportunity_type='volunteering',
            description='Draft.',
            link='https://example.org/hidden-role',
            created_by=self.enabler,
            is_open=False,
        )
        url = reverse('opportunity-detail', kwargs={'pk': draft.pk})
        response = self.client.patch(url, {'is_open': True}, format='json')
        self.assertEqual(response.status_code, 400)
        draft.refresh_from_db()
        self.assertFalse(draft.is_open)

    def test_verified_organisation_can_publish(self):
        make_verified_organisation(self.enabler)
        response = self.client.post(self.list_url, {
            'title': 'Verified role',
            'opportunity_type': 'volunteering',
            'description': 'Open to volunteers.',
            'link': 'https://example.org/verified-role',
            'is_open': True,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data['is_open'])

    def test_micro_tasks_and_leadership_types_are_accepted(self):
        for opportunity_type in ('micro_tasks', 'leadership'):
            response = self.client.post(self.list_url, {
                'title': f'{opportunity_type} role',
                'opportunity_type': opportunity_type,
                'description': 'Public category listing.',
                'link': f'https://example.org/{opportunity_type}',
                'is_open': False,
            }, format='json')
            self.assertEqual(response.status_code, 201, response.data)
            self.assertEqual(response.data['opportunity_type'], opportunity_type)


@override_settings(CACHES=TEST_CACHES)
class SeedDevOpportunitiesCommandTests(TestCase):
    def test_seed_command_is_idempotent_and_creates_open_listings(self):
        from django.core.management import call_command

        call_command('seed_dev_opportunities')
        first_count = Opportunity.objects.filter(
            link__startswith='https://afrivate.africa/seed/opportunities/'
        ).count()
        self.assertGreaterEqual(first_count, 6)

        call_command('seed_dev_opportunities')
        second_count = Opportunity.objects.filter(
            link__startswith='https://afrivate.africa/seed/opportunities/'
        ).count()
        self.assertEqual(first_count, second_count)

        response = APIClient().get(reverse('opportunity-list'))
        self.assertEqual(response.status_code, 200)
        # Paginated public list should surface the seeded rows.
        self.assertGreaterEqual(response.data.get('count', 0), first_count)

    def test_external_listing_names_the_source_organisation(self):
        external = Opportunity.objects.create(
            title='Open grant from BizGrowth Africa',
            opportunity_type='grant',
            description='A real listing.',
            link='https://www.bizgrowthafrica.com/opportunities/example-grant',
            is_external=True,
            source='bizgrowthafrica',
            organization_name='Example Foundation',
            location='Nigeria',
            created_by=None,
        )
        from .serializers import OpportunitySerializer
        payload = OpportunitySerializer(external).data
        self.assertTrue(payload['is_external'])
        self.assertEqual(payload['created_by_name'], 'Example Foundation')
        self.assertIsNone(payload['created_by'])
