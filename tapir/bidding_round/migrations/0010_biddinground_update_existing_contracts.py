from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("bidding_round", "0009_scale_min_amounts_to_share_size"),
    ]

    operations = [
        migrations.AddField(
            model_name="biddinground",
            name="update_existing_contracts",
            field=models.BooleanField(default=False),
        ),
    ]
