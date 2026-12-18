from django.db import migrations, models


def to_new_vocabulary(apps, schema_editor):
    """``DUE`` meant "not exported yet"; ``PAID`` only meant "exported for the bank"."""
    payment = apps.get_model("wirgarten", "Payment")
    payment.objects.filter(status="DUE").update(status="OPEN")
    payment.objects.filter(status="PAID").update(status="EXPORTED")


def to_old_vocabulary(apps, schema_editor):
    payment = apps.get_model("wirgarten", "Payment")
    payment.objects.filter(status="OPEN").update(status="DUE")
    payment.objects.filter(status="EXPORTED").update(status="PAID")


class Migration(migrations.Migration):

    dependencies = [
        ("wirgarten", "0164_merge_20261201_1652"),
        # The bidding round layer added this leaf after the merge above, so without it the graph
        # has two leaves and Django refuses to build the test database.
        ("wirgarten", "0154_orderfeedback_bidding_round"),
    ]

    operations = [
        migrations.RunPython(to_new_vocabulary, to_old_vocabulary),
        migrations.AlterField(
            model_name="payment",
            name="status",
            field=models.CharField(
                choices=[
                    ("OPEN", "Offen"),
                    ("EXPORTED", "An Bank gemeldet"),
                    ("PAID", "Bezahlt"),
                ],
                default="OPEN",
                max_length=8,
            ),
        ),
    ]
