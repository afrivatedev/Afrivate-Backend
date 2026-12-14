from django.db import migrations, models


def backfill_published_at(apps, schema_editor):
    Opportunity = apps.get_model("opportunities", "Opportunity")
    Application = apps.get_model("applications", "Application")
    published_ids = set(
        Opportunity.objects.filter(is_open=True).values_list("pk", flat=True)
    )
    published_ids.update(
        Application.objects.exclude(opportunity_id=None).values_list("opportunity_id", flat=True)
    )
    for opportunity in Opportunity.objects.filter(pk__in=published_ids, published_at__isnull=True):
        opportunity.published_at = opportunity.posted_at
        opportunity.save(update_fields=["published_at"])


class Migration(migrations.Migration):

    dependencies = [
        ("opportunities", "0008_rewrite_placeholder_links"),
        ("applications", "0002_alter_application_opportunity"),
    ]

    operations = [
        migrations.AddField(
            model_name="opportunity",
            name="published_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(backfill_published_at, migrations.RunPython.noop),
    ]
