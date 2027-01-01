from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import viewsets, status, generics
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.exceptions import ValidationError
from django.shortcuts import get_object_or_404
import uuid

from .certificate_pdf import store_certificate_pdf
from .models import EngagementRecord, TaskEntry, Certificate
from .serializers import (
    EngagementRecordSerializer,
    TaskEntrySerializer,
    CertificateSerializer,
    PublicCertificateSerializer
)
from opportunities.models import Opportunity
from user_database.permissions import IsPathfinderUser, IsEnablerUser

class EngagementRecordViewSet(viewsets.ModelViewSet):
    serializer_class = EngagementRecordSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        related = (
            'volunteer',
            'volunteer__profile',
            'volunteer__profile__pathfinder_extra',
            'organization',
            'organization__profile',
            'organization__profile__enabler_extra',
            'opportunity',
            'attested_by_user',
        )
        if user.role == 'pathfinder':
            return EngagementRecord.objects.filter(volunteer=user).select_related(*related)
        elif user.role == 'enabler':
            return EngagementRecord.objects.filter(organization=user).select_related(*related)
        return EngagementRecord.objects.none()

    def perform_destroy(self, instance):
        # A signed-off record backs a certificate, so it cannot be deleted.
        if instance.is_locked:
            raise ValidationError({'detail': 'This record is locked and cannot be deleted.'})
        instance.delete()

    @action(detail=False, methods=['post'], permission_classes=[IsAuthenticated, IsEnablerUser])
    def record(self, request):
        """Organisation only: record work for an existing volunteer account."""
        email = str(request.data.get('volunteer_email') or '').strip()
        role_title = str(request.data.get('role_title') or '').strip()
        if not email or not role_title:
            return Response(
                {'detail': 'A volunteer account email and a role title are required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        volunteer = get_user_model().objects.filter(email__iexact=email, role='pathfinder').first()
        if volunteer is None:
            return Response(
                {'detail': 'No volunteer account uses that email.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        end_date = request.data.get('end_date') or None
        if end_date:
            try:
                datetime.strptime(str(end_date), '%Y-%m-%d')
            except ValueError:
                return Response(
                    {'detail': 'The end date must use the form YYYY-MM-DD.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        total_hours = None
        hours = request.data.get('total_hours')
        if hours not in (None, ''):
            try:
                total_hours = Decimal(str(hours))
            except (InvalidOperation, ValueError):
                return Response(
                    {'detail': 'Hours must be a number.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if total_hours < 0:
                return Response(
                    {'detail': 'Hours cannot be negative.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        opportunity = None
        opportunity_id = request.data.get('opportunity')
        if opportunity_id not in (None, ''):
            opportunity = Opportunity.objects.filter(id=opportunity_id, created_by=request.user).first()
            if opportunity is None:
                return Response(
                    {'detail': 'That role is not one of yours.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if EngagementRecord.objects.filter(volunteer=volunteer, opportunity=opportunity).exists():
                return Response(
                    {'detail': 'An engagement for this volunteer and role already exists.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        engagement = EngagementRecord.objects.create(
            volunteer=volunteer,
            organization=request.user,
            opportunity=opportunity,
            role_title=role_title[:255],
            end_date=end_date,
            total_hours=total_hours,
            status='in_progress',
        )
        return Response(self.get_serializer(engagement).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'], permission_classes=[IsAuthenticated, IsEnablerUser])
    def pending_attestations(self, request):
        """Organization only: View all engagements waiting for attestation."""
        qs = self.get_queryset().filter(status='pending_attestation')
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsPathfinderUser])
    def request_attestation(self, request, pk=None):
        """Volunteer only: Submit engagement for review."""
        engagement = self.get_object()
        if engagement.status != 'in_progress' and engagement.status != 'disputed':
            return Response({'error': 'Can only request attestation for in progress or disputed engagements.'}, status=status.HTTP_400_BAD_REQUEST)
        
        engagement.status = 'pending_attestation'
        engagement.save()
        # TODO: Trigger notification to organization here
        return Response({'status': 'Attestation requested.'})

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsEnablerUser])
    def attest(self, request, pk=None):
        """Organization only: Confirm the details are accurate and lock the record."""
        engagement = self.get_object()
        if engagement.status != 'pending_attestation':
            return Response({'error': 'Can only attest engagements that are pending attestation.'}, status=status.HTTP_400_BAD_REQUEST)
        
        engagement.status = 'attested'
        engagement.attested_by_user = request.user
        engagement.attested_at = timezone.now()
        
        # Optionally save any notes
        notes = request.data.get('attestation_notes', '')
        if notes:
            engagement.attestation_notes = notes
            
        engagement.save()
        
        # TODO: Trigger notification to volunteer here
        return Response({'status': 'Engagement attested successfully.'})

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsEnablerUser])
    def dispute(self, request, pk=None):
        """Organization only: Flag engagement details as incorrect."""
        engagement = self.get_object()
        if engagement.status != 'pending_attestation':
            return Response({'error': 'Can only dispute engagements that are pending attestation.'}, status=status.HTTP_400_BAD_REQUEST)
        
        reason = request.data.get('dispute_reason')
        if not reason:
            return Response({'error': 'dispute_reason is required.'}, status=status.HTTP_400_BAD_REQUEST)
            
        engagement.status = 'disputed'
        engagement.dispute_reason = reason
        engagement.save()
        
        # TODO: Trigger notification to volunteer
        return Response({'status': 'Engagement disputed.'})

    @action(detail=True, methods=['post'], permission_classes=[IsAuthenticated, IsPathfinderUser])
    def generate_certificate(self, request, pk=None):
        """Volunteer only: Generate certificate once attested."""
        from django.conf import settings
        engagement = self.get_object()
        if engagement.status != 'attested':
            return Response({'error': 'Can only generate a certificate for attested engagements.'}, status=status.HTTP_400_BAD_REQUEST)
        
        if hasattr(engagement, 'certificate'):
            return Response({'error': 'Certificate already exists.'}, status=status.HTTP_400_BAD_REQUEST)
            
        cert = Certificate.objects.create(
            engagement_record=engagement
        )
        frontend_url = getattr(settings, 'FRONTEND_URL', 'http://localhost:3000')
        cert.verification_page_url = f"{frontend_url}/verify/{cert.id}"
        cert.save()
        store_certificate_pdf(cert)
        
        return Response(CertificateSerializer(cert).data)

class TaskEntryViewSet(viewsets.ModelViewSet):
    serializer_class = TaskEntrySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        engagement_id = self.kwargs.get('engagement_record_id')
        if not engagement_id:
            return TaskEntry.objects.none()
            
        # Ensure user has access to the engagement
        user = self.request.user
        if user.role == 'pathfinder':
            qs = EngagementRecord.objects.filter(id=engagement_id, volunteer=user)
        else:
            qs = EngagementRecord.objects.filter(id=engagement_id, organization=user)
            
        if not qs.exists():
            return TaskEntry.objects.none()
            
        return TaskEntry.objects.filter(engagement_record_id=engagement_id)

    def _ensure_unlocked(self, engagement):
        # Task entries feed the hours on a certificate, so they freeze with the record.
        if engagement.is_locked:
            raise ValidationError({'detail': 'Tasks cannot be changed while this record is pending attestation or after it has been attested.'})

    def perform_create(self, serializer):
        engagement_id = self.kwargs.get('engagement_record_id')
        user = self.request.user
        # Only the volunteer or the organisation on this record may log tasks on it.
        # Without this check any signed-in user could add hours to someone else's record.
        if user.role == 'pathfinder':
            owned = EngagementRecord.objects.filter(volunteer=user)
        else:
            owned = EngagementRecord.objects.filter(organization=user)
        engagement = get_object_or_404(owned, id=engagement_id)

        self._ensure_unlocked(engagement)

        # Only volunteer can add tasks in our current MVP, or coordinator can add if they need to
        logged_by = 'volunteer' if user.role == 'pathfinder' else 'coordinator'

        serializer.save(engagement_record=engagement, logged_by=logged_by)

    def perform_update(self, serializer):
        self._ensure_unlocked(serializer.instance.engagement_record)
        serializer.save()

    def perform_destroy(self, instance):
        self._ensure_unlocked(instance.engagement_record)
        instance.delete()

def _public_certificates():
    return Certificate.objects.filter(revoked=False).select_related(
        "engagement_record__volunteer__profile__pathfinder_extra",
        "engagement_record__volunteer__profile__enabler_extra",
        "engagement_record__organization__profile__enabler_extra",
        "engagement_record__organization__profile__pathfinder_extra",
        "engagement_record__attested_by_user__profile__enabler_extra",
        "engagement_record__attested_by_user__profile__pathfinder_extra",
    )


class PublicCertificateVerificationView(generics.RetrieveAPIView):
    """
    Publicly accessible endpoint to retrieve certificate details for verification.
    No authentication required.
    """
    queryset = _public_certificates()
    serializer_class = PublicCertificateSerializer
    permission_classes = [AllowAny]
    lookup_field = 'id'

class DownloadCertificatePDFView(generics.RetrieveAPIView):
    """
    Endpoint to download the generated PDF.
    """
    queryset = _public_certificates()
    permission_classes = [AllowAny]
    lookup_field = 'id'
    
    def get(self, request, *args, **kwargs):
        cert = self.get_object()
        if cert.pdf_file:
            return Response({'pdf_url': cert.pdf_file.url})
        try:
            pdf_bytes = store_certificate_pdf(cert)
        except Exception:
            return Response({'error': 'PDF not generated yet.'}, status=status.HTTP_404_NOT_FOUND)
        if cert.pdf_file:
            return Response({'pdf_url': cert.pdf_file.url})
        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="afrivate-certificate-{cert.id}.pdf"'
        return response
