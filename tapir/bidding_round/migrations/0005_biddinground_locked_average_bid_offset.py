from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("bidding_round", "0004_bid_admin_confirmed_bid_entered_by_admin_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="biddinground",
            name="locked_average_bid_offset",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=5),
        ),
    ]
