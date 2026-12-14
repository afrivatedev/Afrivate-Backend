from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("profiles", "0012_enablerprofileextra_industry_contact_name"),
    ]

    operations = [
        migrations.AddField(
            model_name="pathfinderprofileextra",
            name="personal_goal",
            field=models.JSONField(blank=True, null=True),
        ),
    ]
