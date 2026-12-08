from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("profiles", "0011_alter_credential_document"),
    ]

    operations = [
        migrations.AddField(
            model_name="enablerprofileextra",
            name="industry",
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
    ]
