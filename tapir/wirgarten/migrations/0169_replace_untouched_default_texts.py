from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

# key, former default, new default
CHANGED_DEFAULTS = [
    (
        "wirgarten.jokers.explanation_text",
        "Standard Erklärungstext zu Joker und Spende, in der Konfig anzupassen unter 'Erklärungstext zu Joker und/oder Spende'",
        "",
    ),
    (
        "wirgarten.bestellwizard.step4b.waiting_list_modal.text",
        "Diese standard Text zu Warteliste soll in der Konfig unter 'Seite 4B: Produkt-Typ Bestellung - Popup zu Warteliste - Text' angepasst werden",
        "Davon ist gerade nichts mehr frei. Wählst du es trotzdem aus, kommst du damit auf die Warteliste. Sobald freie Kapazitäten vorliegen, schickt dir die Verwaltung einen Link. Erst wenn du dort bestätigst, wird deine Bestellung übernommen.",
    ),
    (
        "wirgarten.bestellwizard.step6c.text",
        "Die wirst auf die Warteliste für deine Bestellung / deinen Ernteanteil eingetragen. Als Mitglied der Genossenschaft/Verein (Fördermitglied) hast du Vorrang bei freiwerdenden Kapazitäten und du erhältst schneller deinen Anteil.",
        "Du wirst auf die Warteliste für deine Bestellung / deinen Ernteanteil eingetragen. Als Mitglied der Genossenschaft/Verein (Fördermitglied) hast du Vorrang bei freiwerdenden Kapazitäten und du erhältst schneller deinen Anteil.",
    ),
]


def forwards(apps: Apps, schema_editor: BaseDatabaseSchemaEditor):
    TapirParameter = apps.get_model("configuration", "TapirParameter")
    for key, former_default, new_default in CHANGED_DEFAULTS:
        parameter = TapirParameter.objects.filter(key=key).first()
        if parameter is None:
            continue
        if parameter.value.split() != former_default.split():
            continue
        parameter.value = new_default
        parameter.save()


class Migration(migrations.Migration):

    dependencies = [
        ("wirgarten", "0168_alter_taxrate_tax_rate"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
