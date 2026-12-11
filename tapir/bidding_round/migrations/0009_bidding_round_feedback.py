from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("bidding_round", "0008_biddinground_contracts_per_growing_period"),
    ]

    operations = [
        migrations.AddField(
            model_name="biddinground",
            name="update_existing_contracts",
            field=models.BooleanField(default=False),
        ),
        migrations.RenameField(
            model_name="biddinground",
            old_name="locked_average_bid_offset",
            new_name="locked_average_bid_rounding",
        ),
        migrations.RemoveField(
            model_name="biddinground",
            name="comment",
        ),
    ]
