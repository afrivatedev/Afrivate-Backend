from django.db import models
from django.utils import timezone
from datetime import timedelta
from django.conf import settings

# Create your models here.
class Opportunity(models.Model):
    class Category(models.TextChoices):
        VOLUNTEERING = 'volunteering', 'Volunteering'
        INTERNSHIP = 'internship', 'Internship'
        SCHOLARSHIP = 'scholarship', 'Scholarship'
        MENTORSHIP = 'mentorship', 'Mentorship'
        FELLOWSHIP = 'fellowship', 'Fellowship'
        CONTRACT = 'contract', 'Contract'
        FULL_TIME = 'full_time', 'Full-time'
        PART_TIME = 'part_time', 'Part-time'
        GRANT = 'grant', 'Grant'
        ACCELERATOR = 'accelerator', 'Accelerator'
        COMPETITION = 'competition', 'Competition'
        TRAINING = 'training', 'Training'
        IMPACT_LOAN = 'impact_loan', 'Impact loan'
        MICRO_TASKS = 'micro_tasks', 'Micro-tasks'
        LEADERSHIP = 'leadership', 'Leadership'

    title = models.CharField(max_length=255, null=False, blank=False)
    opportunity_type = models.CharField(max_length=100, choices=Category.choices, default=Category.VOLUNTEERING, db_index=True)
    description = models.TextField()
    link = models.URLField(null=False, blank=False)
    # Scraped listings have no AfriVate owner. People apply on the original page.
    is_external = models.BooleanField(default=False, db_index=True)
    source = models.CharField(max_length=40, blank=True, default="")
    organization_name = models.CharField(max_length=255, blank=True, default="")
    location = models.CharField(max_length=255, blank=True, default="")
    work_mode = models.CharField(max_length=40, blank=True, default="")
    deadline = models.DateTimeField(null=True, blank=True)
    # location = models.CharField(max_length=255, null=True, blank=True)  # e.g Remote, On-site
    posted_at = models.DateTimeField(auto_now_add=True)
    # Set the first time a role is published. Drafts stay null, so closing a
    # live role cannot reopen the 12-hour content window.
    published_at = models.DateTimeField(null=True, blank=True)
    is_open = models.BooleanField(default=True,db_index=True)
    # Optional applicant target set by the enabler; null means no target.
    target_applicants = models.PositiveIntegerField(null=True, blank=True)
    role_skill_tags = models.JSONField(default=list, blank=True, help_text="List of skills developed in this opportunity")
    custom_questions = models.JSONField(default=list, blank=True, help_text="Screening questions shown on the application form")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_opportunities',
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ['-posted_at']
        unique_together = ('title', 'link')  # Prevent duplicate opportunities

    def __str__(self):
        return self.title
    
    def can_edit(self):
        # Unpublished drafts stay editable. A published role locks 12 hours after it first went live.
        if self.published_at is None:
            return True
        return timezone.now() < self.published_at + timedelta(hours=12)

    def save(self, *args, **kwargs):
        if self.is_open and self.published_at is None:
            self.published_at = timezone.now()
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {"published_at"}
        super().save(*args, **kwargs)