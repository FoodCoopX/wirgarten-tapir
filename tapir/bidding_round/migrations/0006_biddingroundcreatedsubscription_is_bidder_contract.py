from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        (
            "bidding_round",
            "0005_biddinground_locked_average_bid_offset",
        ),
    ]

    operations = [
        migrations.AddField(
            model_name="biddingroundcreatedsubscription",
            name="is_bidder_contract",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="biddingroundcreatedsubscription",
            name="original_quantity",
            field=models.PositiveSmallIntegerField(null=True),
        ),
        migrations.AddField(
            model_name="biddingroundcreatedsubscription",
            name="was_reused",
            field=models.BooleanField(default=False),
        ),
    ]
