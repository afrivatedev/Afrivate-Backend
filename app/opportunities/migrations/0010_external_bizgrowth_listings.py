import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


TYPE_CHOICES = [
    ("volunteering", "Volunteering"),
    ("internship", "Internship"),
    ("scholarship", "Scholarship"),
    ("mentorship", "Mentorship"),
    ("fellowship", "Fellowship"),
    ("contract", "Contract"),
    ("full_time", "Full-time"),
    ("part_time", "Part-time"),
    ("grant", "Grant"),
    ("accelerator", "Accelerator"),
    ("competition", "Competition"),
    ("training", "Training"),
    ("impact_loan", "Impact loan"),
]


class Migration(migrations.Migration):

    dependencies = [
        ("opportunities", "0009_opportunity_published_at"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="opportunity",
            name="is_external",
            field=models.BooleanField(db_index=True, default=False),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="source",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="organization_name",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="location",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="work_mode",
            field=models.CharField(blank=True, default="", max_length=40),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="deadline",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="opportunity",
            name="created_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="created_opportunities",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AlterField(
            model_name="opportunity",
            name="opportunity_type",
            field=models.CharField(
                choices=TYPE_CHOICES,
                db_index=True,
                default="volunteering",
                max_length=100,
            ),
        ),
    ]
