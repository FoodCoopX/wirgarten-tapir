from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

REFERENCE_VALUE_HINT_KEY = "wirgarten.bidding_round.bid.reference_value_hint"
MIN_AMOUNT_HINT_KEY = "wirgarten.bidding_round.bid.min_amount_hint"

OLD_REFERENCE_VALUE_HINT = (
    "Der Richtwert liegt bei {reference_value} pro Anteil und Monat. Er ist eine "
    "Orientierung aus dem Jahresbudget, kein Festpreis."
)
NEW_REFERENCE_VALUE_HINT = (
    "Richtwert: {reference_value} pro Anteil und Monat. Orientierung aus dem "
    "Jahresbudget, kein Festpreis."
)

OLD_MIN_AMOUNT_HINT = (
    "Der Mindestbeitrag für diese Anteilsgröße liegt bei {min_amount_per_size} pro "
    "Monat, also {min_amount} pro Anteil und Monat. Bei deiner Anteilszahl sind das "
    "mindestens {min_total} pro Monat. Darunter kann kein Gebot abgegeben werden; "
    "beim Gebot mit Gebotsspanne gilt er für Wunsch und Schmerzgrenze."
)
NEW_MIN_AMOUNT_HINT = (
    "Mindestbeitrag: {min_amount_per_size} pro Monat für diese Anteilsgröße "
    "({min_amount} pro Anteil, mindestens {min_total} für deine Anteile). Darunter "
    "ist kein Gebot möglich; bei der Gebotsspanne gilt er für Wunsch- und "
    "Schmerzgrenze."
)


def forwards(apps: Apps, schema_editor: BaseDatabaseSchemaEditor):
    TapirParameter = apps.get_model("configuration", "TapirParameter")
    TapirParameter.objects.filter(
        key=REFERENCE_VALUE_HINT_KEY,
        value=OLD_REFERENCE_VALUE_HINT,
    ).update(value=NEW_REFERENCE_VALUE_HINT)
    TapirParameter.objects.filter(
        key=MIN_AMOUNT_HINT_KEY,
        value=OLD_MIN_AMOUNT_HINT,
    ).update(value=NEW_MIN_AMOUNT_HINT)


class Migration(migrations.Migration):
    dependencies = [
        ("wirgarten", "0165_update_bidding_round_pickup_location_hint"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
