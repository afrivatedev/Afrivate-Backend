import json
from pathlib import Path

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.utils.dateparse import parse_datetime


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


def load_bizgrowth(apps, schema_editor):
    Opportunity = apps.get_model("opportunities", "Opportunity")
    path = Path(__file__).resolve().parent.parent / "data" / "bizgrowth_open.json"
    records = json.loads(path.read_text(encoding="utf-8"))
    for record in records:
        posted_at = parse_datetime(record.get("posted_at") or "")
        deadline = parse_datetime(record.get("deadline") or "")
        opportunity, created = Opportunity.objects.get_or_create(
            title=record["title"],
            link=record["link"],
            defaults={
                "opportunity_type": record["opportunity_type"],
                "description": record["description"],
                "is_open": True,
                "is_external": True,
                "source": "bizgrowthafrica",
                "organization_name": record.get("organization_name") or "",
                "location": record.get("location") or "",
                "deadline": deadline,
                "published_at": posted_at,
                "created_by": None,
            },
        )
        if created and posted_at:
            Opportunity.objects.filter(pk=opportunity.pk).update(
                posted_at=posted_at,
                published_at=posted_at,
            )


def remove_bizgrowth(apps, schema_editor):
    Opportunity = apps.get_model("opportunities", "Opportunity")
    Opportunity.objects.filter(source="bizgrowthafrica", is_external=True).delete()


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
        migrations.RunPython(load_bizgrowth, remove_bizgrowth),
    ]
