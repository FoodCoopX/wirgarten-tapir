from django.db import migrations


def set_include_auto_renewed_true(apps, schema_editor):
    BiddingRound = apps.get_model("bidding_round", "BiddingRound")
    BiddingRound.objects.update(include_auto_renewed=True)


class Migration(migrations.Migration):
    dependencies = [
        ("bidding_round", "0012_remove_biddinground_comment"),
    ]

    operations = [
        migrations.RunPython(
            set_include_auto_renewed_true,
            migrations.RunPython.noop,
        ),
    ]
