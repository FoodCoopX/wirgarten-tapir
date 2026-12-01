from django.db import migrations, models


def keep_only_one_supporting_membership(apps, schema_editor):
    AssociationMembershipType = apps.get_model(
        "associations", "AssociationMembershipType"
    )
    supporting_types = list(
        AssociationMembershipType.objects.filter(
            is_supporting_membership=True, deleted=False
        ).order_by("order_in_bestell_wizard", "id")
    )

    for membership_type in supporting_types[1:]:
        membership_type.is_supporting_membership = False
        membership_type.save(update_fields=["is_supporting_membership"])


class Migration(migrations.Migration):

    dependencies = [
        ("associations", "0013_associationmembershiptype_is_supporting_membership"),
    ]

    operations = [
        migrations.RunPython(
            keep_only_one_supporting_membership,
            reverse_code=migrations.RunPython.noop,
        ),
        migrations.AddConstraint(
            model_name="associationmembershiptype",
            constraint=models.UniqueConstraint(
                fields=("is_supporting_membership",),
                condition=models.Q(is_supporting_membership=True, deleted=False),
                name="unique_supporting_membership",
            ),
        ),
    ]
