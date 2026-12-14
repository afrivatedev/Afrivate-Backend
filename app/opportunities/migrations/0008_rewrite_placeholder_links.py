from django.db import migrations


def rewrite_placeholder_links(apps, schema_editor):
    """Old posts stored a generated https://afrivate.com link. Point those at afrivate.africa."""
    Opportunity = apps.get_model("opportunities", "Opportunity")
    for opportunity in Opportunity.objects.filter(link__startswith="https://afrivate.com"):
        remainder = opportunity.link[len("https://afrivate.com"):].lstrip("/")
        if remainder.startswith("opportunities/"):
            new_link = f"https://afrivate.africa/{remainder}"
        elif remainder:
            new_link = f"https://afrivate.africa/opportunities/{remainder}"
        else:
            new_link = "https://afrivate.africa/opportunities"
        new_link = new_link[:200]
        if Opportunity.objects.filter(title=opportunity.title, link=new_link).exclude(pk=opportunity.pk).exists():
            continue
        opportunity.link = new_link
        opportunity.save(update_fields=["link"])


def restore_placeholder_links(apps, schema_editor):
    Opportunity = apps.get_model("opportunities", "Opportunity")
    prefix = "https://afrivate.africa/opportunities/"
    for opportunity in Opportunity.objects.filter(link__startswith=prefix):
        slug = opportunity.link[len(prefix):]
        old_link = f"https://afrivate.com/{slug}"[:200]
        if Opportunity.objects.filter(title=opportunity.title, link=old_link).exclude(pk=opportunity.pk).exists():
            continue
        opportunity.link = old_link
        opportunity.save(update_fields=["link"])


class Migration(migrations.Migration):

    dependencies = [
        ("opportunities", "0007_opportunity_custom_questions"),
    ]

    operations = [
        migrations.RunPython(rewrite_placeholder_links, restore_placeholder_links),
    ]
