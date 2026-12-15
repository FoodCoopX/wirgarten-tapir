from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

RENAMES = {
    "wirgarten.invoice.number.prefix": "wirgarten.invoice.number.pattern",
    "wirgarten.invoice.credit_note.number.prefix": (
        "wirgarten.invoice.credit_note.number.pattern"
    ),
}


def forwards(apps: Apps, schema_editor: BaseDatabaseSchemaEditor):
    TapirParameter = apps.get_model("configuration", "TapirParameter")
    for old_key, new_key in RENAMES.items():
        old_parameter = TapirParameter.objects.filter(key=old_key).first()
        if old_parameter is None:
            continue
        if TapirParameter.objects.filter(key=new_key).exists():
            old_parameter.delete()
            continue
        TapirParameter.objects.filter(key=old_key).update(key=new_key)


class Migration(migrations.Migration):
    dependencies = [
        ("configuration", "0008_split_site_city"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
