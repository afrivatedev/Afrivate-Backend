from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from .models import EngagementRecord, TaskEntry, Certificate

# Fields the volunteer may correct before sign-off. Everything else is
# changed only by the attest / dispute actions.
HOURS_AND_DATES_FIELDS = {'total_hours', 'end_date'}

class TaskEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskEntry
        fields = ['id', 'date', 'description', 'logged_by', 'created_at']
        read_only_fields = ['id', 'logged_by', 'created_at']

class CertificateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Certificate
        fields = ['id', 'skill_summary_text', 'pdf_file', 'verification_page_url', 'issued_at', 'last_updated_at', 'revoked']
        read_only_fields = ['id', 'pdf_file', 'verification_page_url', 'issued_at', 'last_updated_at', 'revoked']

class EngagementRecordSerializer(serializers.ModelSerializer):
    tasks = TaskEntrySerializer(many=True, read_only=True)
    certificate = CertificateSerializer(read_only=True)
    volunteer_name = serializers.SerializerMethodField()
    organization_name = serializers.SerializerMethodField()
    opportunity_title = serializers.SerializerMethodField()
    attested_by_name = serializers.CharField(source='attested_by_user.username', read_only=True, allow_null=True)

    class Meta:
        model = EngagementRecord
        fields = [
            'id', 'volunteer', 'volunteer_name', 'organization', 'organization_name',
            'opportunity', 'opportunity_title', 'role_title', 'role_skill_tags', 'start_date', 'end_date',
            'total_hours', 'status', 'attested_by_user', 'attested_by_name', 'attested_at',
            'attestation_notes', 'dispute_reason', 'created_at', 'updated_at', 'tasks', 'certificate'
        ]
        read_only_fields = [
            'id', 'volunteer', 'volunteer_name', 'organization', 'organization_name',
            'opportunity', 'opportunity_title', 'role_title', 'role_skill_tags', 'start_date', 'status',
            'attested_by_user', 'attested_by_name', 'attested_at', 'created_at', 'updated_at',
            'attestation_notes', 'dispute_reason',
        ]

    def get_volunteer_name(self, obj):
        return _public_person_name(obj.volunteer)

    def get_organization_name(self, obj):
        return _public_person_name(obj.organization)

    def get_opportunity_title(self, obj):
        if obj.opportunity_id:
            try:
                title = (obj.opportunity.title or "").strip()
                if title:
                    return title
            except Exception:
                pass
        return (obj.role_title or "").strip()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        title = (data.get('opportunity_title') or "").strip()
        role = (data.get('role_title') or "").strip()
        # Older accepted applications stored a blank role. Show the opportunity title.
        if not role and title:
            data['role_title'] = title
        if not title and role:
            data['opportunity_title'] = role
        return data

    def validate(self, attrs):
        changed = HOURS_AND_DATES_FIELDS & set(attrs)
        if not changed or self.instance is None:
            return attrs

        request = self.context.get('request')
        if request is not None and self.instance.volunteer_id != request.user.id:
            raise PermissionDenied("Only the volunteer can change hours or dates.")

        if self.instance.is_locked:
            message = ("Hours and dates are locked while this record is pending "
                       "attestation or after it has been attested.")
            raise serializers.ValidationError({field: message for field in changed})
        return attrs

def _public_person_name(user):
    """Prefer a profile name. A missing attestor or profile must not break verification."""
    if user is None:
        return ""
    try:
        extra = user.profile.pathfinder_extra
        name = " ".join(part for part in (extra.first_name, extra.last_name) if part).strip()
        if name:
            return name
    except Exception:
        pass
    try:
        org_name = user.profile.enabler_extra.name
        if org_name:
            return org_name
    except Exception:
        pass
    return user.username or ""


class PublicCertificateSerializer(serializers.ModelSerializer):
    """
    Used for the unauthenticated verification page.
    Only exposes safe fields.
    """
    volunteer_name = serializers.SerializerMethodField()
    organization_name = serializers.SerializerMethodField()
    role_title = serializers.CharField(source='engagement_record.role_title')
    start_date = serializers.DateField(source='engagement_record.start_date')
    end_date = serializers.DateField(source='engagement_record.end_date')
    total_hours = serializers.DecimalField(source='engagement_record.total_hours', max_digits=8, decimal_places=2)
    attested_by_name = serializers.SerializerMethodField()
    attested_at = serializers.DateTimeField(source='engagement_record.attested_at')

    def get_volunteer_name(self, obj):
        return _public_person_name(obj.engagement_record.volunteer)

    def get_organization_name(self, obj):
        return _public_person_name(obj.engagement_record.organization)

    def get_attested_by_name(self, obj):
        return _public_person_name(obj.engagement_record.attested_by_user)

    class Meta:
        model = Certificate
        fields = [
            'id', 'volunteer_name', 'organization_name', 'role_title',
            'start_date', 'end_date', 'total_hours', 'attested_by_name',
            'attested_at', 'skill_summary_text', 'pdf_file', 'issued_at',
            'revoked', 'revoked_reason'
        ]
