from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('opportunities', '0006_opportunity_role_skill_tags'),
    ]

    operations = [
        migrations.AddField(
            model_name='opportunity',
            name='custom_questions',
            field=models.JSONField(blank=True, default=list, help_text='Screening questions shown on the application form'),
        ),
    ]
