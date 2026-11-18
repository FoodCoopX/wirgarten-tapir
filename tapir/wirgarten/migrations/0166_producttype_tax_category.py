from django.db import migrations, models


def set_tax_category_from_parameter(apps, schema_editor):
    ProductType = apps.get_model("wirgarten", "ProductType")
    TapirParameter = apps.get_model("configuration", "TapirParameter")

    previous = (
        TapirParameter.objects.filter(
            key="wirgarten.invoice.product_contracts.tax_category"
        )
        .values_list("value", flat=True)
        .first()
    )
    ProductType.objects.update(tax_category="O" if previous == "O" else "TAX_RATE")
    TapirParameter.objects.filter(
        key="wirgarten.invoice.product_contracts.tax_category"
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("configuration", "0007_tapirparameter_remove_field_required"),
        ("wirgarten", "0165_payment_paid_on"),
    ]

    operations = [
        migrations.AddField(
            model_name="producttype",
            name="tax_category",
            field=models.CharField(
                choices=[
                    ("TAX_RATE", "Satz aus Steuersatz"),
                    ("O", "Nicht steuerbar"),
                ],
                default="TAX_RATE",
                max_length=16,
                verbose_name="Steuerkategorie",
            ),
        ),
        migrations.RunPython(
            set_tax_category_from_parameter, migrations.RunPython.noop
        ),
    ]
