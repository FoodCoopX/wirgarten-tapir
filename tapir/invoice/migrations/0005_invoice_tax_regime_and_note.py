from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("invoice", "0004_invoiceitem_tax_category_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="invoice",
            name="tax_regime",
            field=models.CharField(
                choices=[
                    ("STANDARD", "Regelbesteuerung (§ 12 UStG, 7 %/19 %)"),
                    (
                        "SECTION_24",
                        "Durchschnittssätze (§ 24 UStG, 7,8 %/5,5 %/19 %)",
                    ),
                    (
                        "SECTION_19",
                        "Kleinunternehmer (§ 19 UStG, E / 0 %)",
                    ),
                ],
                default="STANDARD",
                max_length=16,
                blank=True,
            ),
        ),
        migrations.AddField(
            model_name="invoice",
            name="tax_note",
            field=models.CharField(blank=True, default="", max_length=256),
        ),
    ]
