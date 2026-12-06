from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

REFERENCE_VALUE_HINT_KEY = "wirgarten.bidding_round.bid.reference_value_hint"
MIN_AMOUNT_HINT_KEY = "wirgarten.bidding_round.bid.min_amount_hint"
MONTHLY_HINT_KEY = "wirgarten.bidding_round.bid.monthly_hint"
PRICE_NOTE_KEY = "wirgarten.bidding_round.public.price_note"

OLD_REFERENCE_VALUE_HINTS = (
    "Der Richtwert liegt bei {reference_value} pro Anteil und Monat. Er ist eine "
    "Orientierung aus dem Jahresbudget, kein Festpreis.",
    "Richtwert: {reference_value} pro Anteil und Monat. Orientierung aus dem "
    "Jahresbudget, kein Festpreis.",
    "Orientierung, kein Festpreis.",
)
NEW_REFERENCE_VALUE_HINT = "Orientierung, kein Festpreis"

OLD_MIN_AMOUNT_HINTS = (
    "Der Mindestbeitrag für diese Anteilsgröße liegt bei {min_amount_per_size} pro "
    "Monat, also {min_amount} pro Anteil und Monat. Bei deiner Anteilszahl sind das "
    "mindestens {min_total} pro Monat. Darunter kann kein Gebot abgegeben werden; "
    "beim Gebot mit Gebotsspanne gilt er für Wunsch und Schmerzgrenze.",
    "Mindestbeitrag: {min_amount_per_size} pro Monat für diese Anteilsgröße "
    "({min_amount} pro Anteil, mindestens {min_total} für deine Anteile). Darunter "
    "ist kein Gebot möglich; bei der Gebotsspanne gilt er für Wunsch- und "
    "Schmerzgrenze.",
    "Untergrenze für dein Gebot; gilt auch für Wunsch- und Schmerzgrenze.",
)
NEW_MIN_AMOUNT_HINT = "gilt auch für Wunsch- und Schmerzgrenze"

OLD_MONTHLY_HINTS = ("Alle Beträge sind Monatsbeträge (€/Monat).",)
NEW_MONTHLY_HINT = "Alle Beträge: €/Monat."

OLD_PRICE_NOTES = (
    "Alle Beträge sind Endbeträge; eine anfallende Umsatzsteuer ist enthalten.",
)
NEW_PRICE_NOTE = "Inkl. USt. (Endbeträge)."


def forwards(apps: Apps, schema_editor: BaseDatabaseSchemaEditor):
    TapirParameter = apps.get_model("configuration", "TapirParameter")
    TapirParameter.objects.filter(
        key=REFERENCE_VALUE_HINT_KEY,
        value__in=OLD_REFERENCE_VALUE_HINTS,
    ).update(value=NEW_REFERENCE_VALUE_HINT)
    TapirParameter.objects.filter(
        key=MIN_AMOUNT_HINT_KEY,
        value__in=OLD_MIN_AMOUNT_HINTS,
    ).update(value=NEW_MIN_AMOUNT_HINT)
    TapirParameter.objects.filter(
        key=MONTHLY_HINT_KEY,
        value__in=OLD_MONTHLY_HINTS,
    ).update(value=NEW_MONTHLY_HINT)
    TapirParameter.objects.filter(
        key=PRICE_NOTE_KEY,
        value__in=OLD_PRICE_NOTES,
    ).update(value=NEW_PRICE_NOTE)


class Migration(migrations.Migration):
    dependencies = [
        ("wirgarten", "0165_update_bidding_round_pickup_location_hint"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
