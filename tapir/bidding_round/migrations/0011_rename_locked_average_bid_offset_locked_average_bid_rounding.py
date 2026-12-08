from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("bidding_round", "0010_biddinground_update_existing_contracts"),
    ]

    operations = [
        migrations.RenameField(
            model_name="biddinground",
            old_name="locked_average_bid_offset",
            new_name="locked_average_bid_rounding",
        ),
    ]
