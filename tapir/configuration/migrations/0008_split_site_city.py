from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor

CITY_KEY = "wirgarten.site.city"
POSTCODE_KEY = "wirgarten.site.postcode"


def forwards(apps: Apps, schema_editor: BaseDatabaseSchemaEditor):
    TapirParameter = apps.get_model("configuration", "TapirParameter")
    city_parameter = TapirParameter.objects.filter(key=CITY_KEY).first()
    if city_parameter is None:
        return

    value = (city_parameter.value or "").strip()
    head, separator, tail = value.partition(" ")
    if separator and head.isdigit():
        postcode, city = head, tail.strip()
    else:
        postcode, city = "", value

    city_parameter.value = city
    city_parameter.save(update_fields=["value"])

    postcode_parameter = TapirParameter.objects.filter(key=POSTCODE_KEY).first()
    if postcode_parameter is None:
        TapirParameter.objects.create(
            key=POSTCODE_KEY,
            label="Postleitzahl",
            description="Die Postleitzahl des Standorts. Beispiel: '21339'",
            category=city_parameter.category,
            datatype=city_parameter.datatype,
            order_priority=850,
            value=postcode,
        )
    elif not (postcode_parameter.value or "").strip():
        postcode_parameter.value = postcode
        postcode_parameter.save(update_fields=["value"])


class Migration(migrations.Migration):
    dependencies = [
        ("configuration", "0007_tapirparameter_remove_field_required"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
