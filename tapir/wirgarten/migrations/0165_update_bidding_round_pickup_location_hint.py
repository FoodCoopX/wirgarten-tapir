from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

PICKUP_LOCATION_HINT_KEY = "wirgarten.bidding_round.public.pickup_location_hint"
CHANGE_BEFORE_BID_HINT_KEY = "wirgarten.bidding_round.bid.change_before_bid_hint"
MIN_AMOUNT_HINT_KEY = "wirgarten.bidding_round.bid.min_amount_hint"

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
OLD_MIN_AMOUNT_HINT = (
    "Der Mindestbeitrag liegt bei {min_amount} pro Anteil und Monat. Bei deiner "
    "Anteilszahl sind das mindestens {min_total} pro Monat. Darunter kann kein "
    "Gebot abgegeben werden; beim Gebot mit Gebotsspanne gilt er für Wunsch und "
    "Schmerzgrenze."
)
NEW_MIN_AMOUNT_HINT = (
    "Der Mindestbeitrag für diese Anteilsgröße liegt bei {min_amount_per_size} pro "
    "Monat, also {min_amount} pro Anteil und Monat. Bei deiner Anteilszahl sind das "
    "mindestens {min_total} pro Monat. Darunter kann kein Gebot abgegeben werden; "
    "beim Gebot mit Gebotsspanne gilt er für Wunsch und Schmerzgrenze."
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
    TapirParameter.objects.filter(
        key=MIN_AMOUNT_HINT_KEY,
        value=OLD_MIN_AMOUNT_HINT,
    ).update(value=NEW_MIN_AMOUNT_HINT)


class Migration(migrations.Migration):
    dependencies = [
        ("wirgarten", "0154_orderfeedback_bidding_round"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
