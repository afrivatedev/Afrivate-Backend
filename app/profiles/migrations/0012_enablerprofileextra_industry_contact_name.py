# Generated for the audit fix that stores organization industry and contact person.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('profiles', '0011_alter_credential_document'),
    ]

    operations = [
        migrations.AddField(
            model_name='enablerprofileextra',
            name='industry',
            field=models.CharField(blank=True, default='', max_length=100),
        ),
        migrations.AddField(
            model_name='enablerprofileextra',
            name='contact_name',
            field=models.CharField(blank=True, default='', max_length=100),
        ),
    ]
