from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator
from organizations.verification import PUBLISH_BLOCKED_MESSAGE, user_can_publish_publicly
from .models import Opportunity

# write serializers here
class OpportunitySerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()
    applications_count = serializers.SerializerMethodField()
    organization_tier = serializers.SerializerMethodField()

    def get_created_by_name(self, obj):
        if obj.is_external:
            return obj.organization_name or ""
        if obj.created_by_id is None:
            return obj.organization_name or ""
        try:
            return obj.created_by.profile.enabler_extra.name
        except Exception:
            return obj.created_by.username

    def get_applications_count(self, obj):
        return obj.applicants.count()

    def get_organization_tier(self, obj):
        """Active organization tier for the person who posted the role. Empty when none is active."""
        if obj.created_by_id is None:
            return ""
        try:
            organizations = obj.created_by.organizations_created.all()
        except Exception:
            return ""
        labels = {"tier_1": "Tier 1", "tier_2": "Tier 2", "tier_3": "Tier 3"}
        for organization in organizations:
            if organization.tier_status == "active":
                return labels.get(organization.tier, "")
        return ""


    class Meta:
        model = Opportunity
        fields = [
            'id', 'title', 'opportunity_type', 'description',
            'link', 'posted_at', 'is_open', 'created_by_name', 'created_by',
            'target_applicants', 'applications_count', 'custom_questions',
            'organization_tier',
            'is_external', 'source', 'organization_name', 'location',
            'work_mode', 'deadline',
        ]
        
        read_only_fields = [
            'created_by', 'posted_at', 'is_external', 'source',
            'organization_name', 'location', 'work_mode', 'deadline',
        ]
        # UniqueTogetherValidator catches (title, link) duplicates and returns a clean 400.
        # The model also has unique_together which would raise an IntegrityError without this.
        validators = [
            UniqueTogetherValidator(
                queryset=Opportunity.objects.all(),
                fields=['title', 'link'],
                message="An opportunity with this title and link already exists.",
            )
        ]

    def validate_custom_questions(self, value):
        if not value:
            return []
        if not isinstance(value, list):
            raise serializers.ValidationError("Questions must be a list.")
        if len(value) > 5:
            raise serializers.ValidationError("Ask no more than 5 questions.")
        cleaned = []
        for item in value:
            text = item.get("question") if isinstance(item, dict) else item
            text = str(text or "").strip()
            if not text:
                continue
            if len(text) > 300:
                raise serializers.ValidationError("Each question must be 300 characters or fewer.")
            cleaned.append(text)
        return cleaned

    def validate_link(self, value):
        # Enforce HTTPS — plain HTTP links would expose applicants to MITM redirects.
        if not value.startswith('https://'):
            raise serializers.ValidationError("For security, all opportunity links must use HTTPS.")
        return value

    def validate(self, data):
        # Edit window check runs only on updates (self.instance is set).
        # Content edits are locked 12 hours after posting (Opportunity.can_edit),
        # but changing is_open (close/reopen) stays allowed at any age — it's
        # lifecycle management, and DELETE already closes posts with applicants
        # regardless of how old they are.
        if self.instance and not self.instance.can_edit():
            # published_at stays set after the first time a role goes live, so
            # closing it and editing later cannot bypass the 12-hour lock.
            changed_content_fields = [
                field for field, value in data.items()
                if field not in ('is_open', 'published_at') and getattr(self.instance, field) != value
            ]
            if changed_content_fields and self.instance.published_at:
                raise serializers.ValidationError(
                    "The edit window for this opportunity has closed (12h limit)."
                )

        # Public listings need a fully verified organisation. Drafts stay allowed.
        # Already-open roles can still be edited or closed without re-checking.
        if self.instance is None:
            becoming_public = data.get('is_open', True)
        else:
            becoming_public = data.get('is_open') is True and not self.instance.is_open
        if becoming_public:
            request = self.context.get('request')
            user = getattr(request, 'user', None)
            if user is not None and getattr(user, 'is_authenticated', False):
                if not user_can_publish_publicly(user):
                    raise serializers.ValidationError({'is_open': PUBLISH_BLOCKED_MESSAGE})
        return data
