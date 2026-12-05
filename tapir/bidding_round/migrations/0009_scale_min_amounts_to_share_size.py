from decimal import Decimal

from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor


def forwards(apps: Apps, schema_editor: BaseDatabaseSchemaEditor):
    BiddingRoundProductPrice = apps.get_model(
        "bidding_round", "BiddingRoundProductPrice"
    )
    for price in BiddingRoundProductPrice.objects.filter(
        min_amount__isnull=False, size__gt=0
    ):
        price.min_amount = (price.min_amount * price.size).quantize(Decimal("0.01"))
        price.save(update_fields=["min_amount"])


def backwards(apps: Apps, schema_editor: BaseDatabaseSchemaEditor):
    BiddingRoundProductPrice = apps.get_model(
        "bidding_round", "BiddingRoundProductPrice"
    )
    for price in BiddingRoundProductPrice.objects.filter(
        min_amount__isnull=False, size__gt=0
    ):
        price.min_amount = (price.min_amount / price.size).quantize(Decimal("0.01"))
        price.save(update_fields=["min_amount"])


class Migration(migrations.Migration):
    dependencies = [
        ("bidding_round", "0008_biddinground_contracts_per_growing_period"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
