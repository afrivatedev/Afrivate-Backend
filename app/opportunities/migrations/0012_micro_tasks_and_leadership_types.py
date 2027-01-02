from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("opportunities", "0011_load_bizgrowth_listings"),
    ]

    operations = [
        migrations.AlterField(
            model_name="opportunity",
            name="opportunity_type",
            field=models.CharField(
                choices=[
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
                    ("micro_tasks", "Micro-tasks"),
                    ("leadership", "Leadership"),
                ],
                db_index=True,
                default="volunteering",
                max_length=100,
            ),
        ),
    ]
