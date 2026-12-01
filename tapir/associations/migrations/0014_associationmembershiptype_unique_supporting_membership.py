from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("associations", "0013_associationmembershiptype_is_supporting_membership"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="associationmembershiptype",
            constraint=models.UniqueConstraint(
                fields=("is_supporting_membership",),
                condition=models.Q(is_supporting_membership=True, deleted=False),
                name="unique_supporting_membership",
            ),
        ),
    ]
