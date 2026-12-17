import json
from pathlib import Path

from django.db import migrations
from django.utils.dateparse import parse_datetime


def load_bizgrowth(apps, schema_editor):
    Opportunity = apps.get_model("opportunities", "Opportunity")
    path = Path(__file__).resolve().parent.parent / "data" / "bizgrowth_open.json"
    records = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for record in records:
        posted_at = parse_datetime(record.get("posted_at") or "")
        rows.append(
            Opportunity(
                title=(record["title"] or "")[:255],
                link=record["link"],
                opportunity_type=record["opportunity_type"],
                description=record["description"],
                is_open=True,
                is_external=True,
                source="bizgrowthafrica",
                organization_name=(record.get("organization_name") or "")[:255],
                location=(record.get("location") or "")[:255],
                deadline=parse_datetime(record.get("deadline") or ""),
                posted_at=posted_at,
                published_at=posted_at,
                created_by=None,
            )
        )
    Opportunity.objects.bulk_create(rows, batch_size=100, ignore_conflicts=True)


def remove_bizgrowth(apps, schema_editor):
    Opportunity = apps.get_model("opportunities", "Opportunity")
    Opportunity.objects.filter(source="bizgrowthafrica", is_external=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("opportunities", "0010_external_bizgrowth_listings"),
    ]

    operations = [
        migrations.RunPython(load_bizgrowth, remove_bizgrowth),
    ]
