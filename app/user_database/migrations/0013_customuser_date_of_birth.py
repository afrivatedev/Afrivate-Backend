from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("user_database", "0012_customuser_is_suspended"),
    ]

    operations = [
        migrations.AddField(
            model_name="customuser",
            name="date_of_birth",
            field=models.DateField(blank=True, null=True),
        ),
    ]
