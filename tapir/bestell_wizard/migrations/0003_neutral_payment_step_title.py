from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor


def update_payment_title(apps: Apps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    parameter_model = apps.get_model("configuration", "TapirParameter")
    parameter_model.objects.using(schema_editor.connection.alias).filter(
        key="wirgarten.bestellwizard.step9.title",
        value="Für die Abwicklung der Zahlungen benötigen wir noch deine Bankverbindung.",
    ).update(value="Zahlung")


class Migration(migrations.Migration):
    dependencies = [
        (
            "bestell_wizard",
            "0002_producttypeaccordioninbestellwizard_created_at_and_more",
        ),
        ("configuration", "0007_tapirparameter_remove_field_required"),
    ]

    operations = [
        migrations.RunPython(update_payment_title, migrations.RunPython.noop),
    ]
