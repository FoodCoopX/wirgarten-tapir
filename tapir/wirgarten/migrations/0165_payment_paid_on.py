from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("wirgarten", "0164_payment_status_open_exported"),
    ]

    operations = [
        migrations.AddField(
            model_name="payment",
            name="paid_on",
            field=models.DateField(blank=True, null=True),
        ),
    ]
