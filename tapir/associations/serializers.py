from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from rest_framework.fields import (
    SerializerMethodField,
    CharField,
    DateField,
    ListField,
    IntegerField,
)
from rest_framework.serializers import ModelSerializer, Serializer

from tapir.associations.models import (
    AssociationMembershipType,
    AssociationMembershipTypePrice,
    AssociationMembership,
)
from tapir.associations.services.association_membership_type_availability_validator import (
    AssociationMembershipTypeAvailabilityValidator,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.utils import legal_status_is_association


class AssociationMembershipTypePriceSerializer(ModelSerializer):
    class Meta:
        model = AssociationMembershipTypePrice
        fields = "__all__"

    price_as_float = serializers.SerializerMethodField()

    @staticmethod
    def get_price_as_float(price: AssociationMembershipTypePrice) -> float:
        return float(price.price.quantize(Decimal("0.01")))


class AssociationMembershipTypeSerializer(ModelSerializer):
    class Meta:
        model = AssociationMembershipType
        fields = "__all__"
        validators = []

    prices = SerializerMethodField()
    can_be_hard_deleted = SerializerMethodField()

    @extend_schema_field(AssociationMembershipTypePriceSerializer(many=True))
    def get_prices(
        self, membership_type: AssociationMembershipType
    ) -> list[AssociationMembershipTypePrice]:
        cache = self.context["cache"]
        return AssociationMembershipTypePriceSerializer(
            TapirCache.get_association_membership_type_prices(
                type_id=membership_type.id, cache=cache
            ),
            many=True,
        ).data

    def get_can_be_hard_deleted(
        self, membership_type: AssociationMembershipType
    ) -> bool:
        cache = self.context["cache"]
        at_least_one_membership_exists = any(
            membership.type_id == membership_type.id
            for membership in TapirCache.get_all_association_memberships(cache=cache)
        )
        return not at_least_one_membership_exists

    def validate(self, attrs):
        is_supporting = attrs.get(
            "is_supporting_membership",
            getattr(self.instance, "is_supporting_membership", False),
        )
        is_hidden = attrs.get(
            "hidden_in_bestell_wizard",
            getattr(self.instance, "hidden_in_bestell_wizard", False),
        )
        is_deleted = attrs.get("deleted", getattr(self.instance, "deleted", False))
        if is_supporting and not is_deleted:
            existing = AssociationMembershipType.objects.filter(
                is_supporting_membership=True, deleted=False
            )
            if self.instance is not None:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise serializers.ValidationError(
                    {
                        "is_supporting_membership": (
                            "Es kann nur ein Mitgliedschaftstyp als "
                            "Fördermitgliedschaft markiert werden."
                        )
                    }
                )

        if legal_status_is_association(cache=self.context.get("cache", {})):
            existing_id = self.instance.pk if self.instance is not None else None
            if not AssociationMembershipTypeAvailabilityValidator.at_least_one_selectable_type_remains(
                existing_id=existing_id,
                is_supporting=is_supporting,
                is_hidden=is_hidden,
                is_deleted=is_deleted,
            ):
                raise serializers.ValidationError(
                    {
                        "non_field_errors": [
                            AssociationMembershipTypeAvailabilityValidator.ERROR_MESSAGE
                        ]
                    }
                )

        return attrs


class AssociationMembershipSerializer(ModelSerializer):
    class Meta:
        model = AssociationMembership
        fields = "__all__"

    type = AssociationMembershipTypeSerializer()


class AdminSetAssociationMembershipRequestSerializer(Serializer):
    member_id = CharField()
    membership_type_id = CharField()
    start_date = DateField()


class MemberAssociationMembershipDetailsSerializer(Serializer):
    memberships = AssociationMembershipSerializer(many=True)
    order_wizard_url = CharField(allow_null=True)
    contact_email = serializers.EmailField()
    deposits_enabled = serializers.BooleanField()


class ExistingMemberUpdatesAssociationMembershipRequest(Serializer):
    member_id = CharField()
    association_membership_type_id = CharField()
    iban = serializers.CharField(required=False, allow_blank=True)
    account_owner = serializers.CharField(required=False, allow_blank=True)


class SetAssociationMembershipEndDateRequestSerializer(Serializer):
    membership_id = CharField()
    end_date = DateField()


class GraphDatasetSerializer(Serializer):
    name = CharField()
    color = CharField()
    values = ListField(child=IntegerField())


class NumberOfAssociationMembersPerMonthResponseSerializer(Serializer):
    labels = ListField(child=CharField())
    datasets = GraphDatasetSerializer(many=True)


class PublicAssociationDepositSettingsSerializer(Serializer):
    enabled = serializers.BooleanField()
    name = CharField()
    minimum = serializers.DecimalField(
        max_digits=8, decimal_places=2, coerce_to_string=False
    )
    increment = serializers.DecimalField(
        max_digits=8, decimal_places=2, coerce_to_string=False
    )
    deposit_required_for_supporting_members = serializers.BooleanField()
    signup_text = CharField()
    allow_larger_signup = serializers.BooleanField()
    allow_individual_agreement = serializers.BooleanField()
    individual_agreement_label = CharField()


class AssociationDepositDetailsSerializer(Serializer):
    name = CharField()
    amount = serializers.DecimalField(
        max_digits=10, decimal_places=2, coerce_to_string=False
    )
    agreement_requested = serializers.BooleanField()
    can_increase = serializers.BooleanField()
    collectable_amount = serializers.DecimalField(
        max_digits=10, decimal_places=2, coerce_to_string=False
    )
    can_collect = serializers.BooleanField()
    minimum = serializers.DecimalField(
        max_digits=8, decimal_places=2, coerce_to_string=False
    )
    increment = serializers.DecimalField(
        max_digits=8, decimal_places=2, coerce_to_string=False
    )


class IncreaseAssociationDepositRequestSerializer(Serializer):
    total_amount = serializers.DecimalField(max_digits=8, decimal_places=2)
    confirmation = serializers.BooleanField()


class CollectAssociationDepositRequestSerializer(Serializer):
    amount = serializers.DecimalField(max_digits=8, decimal_places=2)
    confirmation = serializers.BooleanField()
