from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

PICKUP_LOCATION_HINT_KEY = "wirgarten.bidding_round.public.pickup_location_hint"
CHANGE_BEFORE_BID_HINT_KEY = "wirgarten.bidding_round.bid.change_before_bid_hint"

OLD_PICKUP_LOCATION_HINT = "Du kannst deinen Abholort im Mitgliederbereich ändern."
NEW_PICKUP_LOCATION_HINT = (
    "Wenn du deinen Abholort oder deine Anteilsgröße zur neuen Saison ändern möchtest, "
    "mach das bitte vor der Gebotsabgabe. Den Abholort kannst du im Mitgliederbereich "
    "ändern; eine andere Anteilsgröße muss je nach Situation über die Organisation "
    "angepasst werden. In der Beitragsrunde selbst sind beide nicht einstellbar."
)
OLD_CHANGE_BEFORE_BID_HINT = (
    "Wenn du deinen Abholort oder deine Anteilsgröße zur neuen Saison ändern möchtest, "
    "mach das bitte <strong>vor</strong> der Gebotsabgabe. Den Abholort kannst du im "
    "Mitgliederbereich ändern; eine andere Anteilsgröße muss je nach Situation über die "
    "Organisation angepasst werden. In der Beitragsrunde selbst sind beide nicht einstellbar."
)


def forwards(apps: Apps, schema_editor: BaseDatabaseSchemaEditor):
    TapirParameter = apps.get_model("configuration", "TapirParameter")
    TapirParameter.objects.filter(
        key=PICKUP_LOCATION_HINT_KEY,
        value=OLD_PICKUP_LOCATION_HINT,
    ).update(value=NEW_PICKUP_LOCATION_HINT)
    TapirParameter.objects.filter(
        key=CHANGE_BEFORE_BID_HINT_KEY,
        value=OLD_CHANGE_BEFORE_BID_HINT,
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("wirgarten", "0154_orderfeedback_bidding_round"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
