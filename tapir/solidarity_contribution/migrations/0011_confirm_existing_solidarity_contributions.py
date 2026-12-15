from django.db import migrations
from django.db.models import F


def confirm_existing_solidarity_contributions(apps, schema):
    solidarity_contribution_model = apps.get_model(
        "solidarity_contribution", "SolidarityContribution"
    )
    solidarity_contribution_model.objects.update(admin_confirmed=F("created_at"))


class Migration(migrations.Migration):

    dependencies = [
        ("solidarity_contribution", "0010_solidaritycontribution_admin_confirmed"),
    ]

    operations = [
        migrations.RunPython(
            confirm_existing_solidarity_contributions,
            reverse_code=migrations.RunPython.noop,
        )
    ]
