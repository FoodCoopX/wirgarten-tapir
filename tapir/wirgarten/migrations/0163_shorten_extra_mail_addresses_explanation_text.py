from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

KEY = "wirgarten.emails.explanation_text_extra_mail_addresses"

FORMER_DEFAULTS = [
    """<p>
        Du kannst hier zusätzliche Mail-Adressen hinzufügen. Alle Mails
        die du von hier bekommst werden zusätzlich an alle diese Adressen
        versendet.
</p>
<p>
          Vor eine zusätzliche Adresse die Mails bekommt, muss sie bestätigt
        werden. Dafür wird ein einzigartigem Link an der zusätzliche
        Adresse versendet.
</p>""",
    """<p>
        Du kannst hier zusätzliche Mail-Adressen hinzufügen. Alle Mailings werden dann nach der Bestätigung der neuen Emailadresse auch an diese versendet. An die neue Email-Adresse wird ein Bestätigungslink versendet.
</p>""",
    """<p>
        Du kannst hier zusätzliche E-Mail-Adressen hinzufügen. Alle Mailings werden dann nach der Bestätigung der neuen E-Mail-Adresse auch an diese versendet. An die neue E-Mail-Adresse wird ein Bestätigungslink versendet.
</p>""",
    """<p>
        Du kannst hier zusätzliche E-Mail-Adressen hinzufügen. An die neue E-Mail-Adresse wird ein Bestätigungslink versendet.
</p>
<p>
        Wenn die Adresse auch persönliche Mails erhält, bekommt sie nach der Bestätigung eine Kopie aller Mails an deine Hauptadresse (Verträge, Abholung, Rundmails an alle Mitglieder) und übernimmt deine Anmeldungen zu Mail-Kategorien und Mailinglisten. Sonst erhält sie nur die Mails der Kategorien und Mailinglisten, für die sie selbst angemeldet ist.
</p>
<p>
        Die Anmeldungen werden nur bei der ersten Bestätigung übernommen. Danach verwaltet die Adresse ihre Abos selbst, über einen Link, den du ihr mit "Link senden" schicken kannst. Wenn du persönliche Mails erst später einschaltest, werden keine Anmeldungen übernommen.
</p>""",
]

NEW_DEFAULT = """<p>
        Du kannst hier weitere E-Mail-Adressen eintragen. An die neue Adresse schicken wir einen Bestätigungslink. Erst nach der Bestätigung bekommt sie Mails.
</p>"""


def forwards(apps: Apps, schema_editor: BaseDatabaseSchemaEditor):
    TapirParameter = apps.get_model("configuration", "TapirParameter")
    parameter = TapirParameter.objects.filter(key=KEY).first()
    if parameter is None:
        return
    if parameter.value.split() not in [text.split() for text in FORMER_DEFAULTS]:
        return
    parameter.value = NEW_DEFAULT
    parameter.save()


class Migration(migrations.Migration):

    dependencies = [
        ("wirgarten", "0162_memberextraemail_remove_secret"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
