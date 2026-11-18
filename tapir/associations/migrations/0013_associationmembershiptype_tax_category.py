from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("associations", "0012_associationmembership_deposit_agreement_requested_at"),
    ]

    operations = [
        migrations.AddField(
            model_name="associationmembershiptype",
            name="tax_category",
            field=models.CharField(
                choices=[("O", "Nicht steuerbar")],
                default="O",
                max_length=16,
                verbose_name="Steuerkategorie",
            ),
        ),
    ]
