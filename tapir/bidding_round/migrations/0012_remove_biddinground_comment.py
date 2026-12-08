from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        (
            "bidding_round",
            "0011_rename_locked_average_bid_offset_locked_average_bid_rounding",
        ),
    ]

    operations = [
        migrations.RemoveField(
            model_name="biddinground",
            name="comment",
        ),
    ]
