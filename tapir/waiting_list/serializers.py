from decimal import Decimal

from rest_framework import serializers

from tapir.associations.models import AssociationDepositPaymentOption
from tapir.core.config import LEGAL_STATUS_OPTIONS

from tapir.deliveries.serializers import (
    SubscriptionSerializer,
)
from tapir.pickup_locations.serializers import (
    DeliveryAddressSerializer,
    PublicPickupLocationSerializer,
    PickupLocationSerializer,
    StoredDeliveryAddressSerializer,
)
from tapir.products.serializers import PublicProductSerializer, ProductSerializer
from tapir.wirgarten.models import (
    WaitingListEntry,
    WaitingListProductWish,
    WaitingListPickupLocationWish,
)


class WaitingListProductWishSerializer(serializers.ModelSerializer):
    class Meta:
        model = WaitingListProductWish
        exclude = ["created_at", "updated_at"]

    product = ProductSerializer()


class PublicWaitingListProductWishSerializer(serializers.ModelSerializer):
    class Meta:
        model = WaitingListProductWish
        fields = ["product", "quantity"]

    product = PublicProductSerializer()


class WaitingListPickupLocationWishSerializer(serializers.ModelSerializer):
    class Meta:
        model = WaitingListPickupLocationWish
        exclude = ["created_at", "updated_at"]

    pickup_location = PickupLocationSerializer()


class WaitingListEntryDetailsSerializer(serializers.Serializer):
    id = serializers.CharField()
    link_key = serializers.CharField(required=False)
    member_no = serializers.IntegerField()
    member_already_exists = serializers.BooleanField()
    url_to_member_profile = serializers.CharField(required=False)
    waiting_since = serializers.DateTimeField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    email = serializers.EmailField()
    phone_number = serializers.CharField()
    street = serializers.CharField()
    street_2 = serializers.CharField()
    postcode = serializers.CharField()
    city = serializers.CharField()
    country = serializers.CharField()
    birthdate = serializers.DateField(required=False)
    account_owner = serializers.CharField(required=False)
    iban = serializers.CharField(required=False)
    date_of_entry_in_cooperative = serializers.DateField(required=False)
    current_pickup_location = PickupLocationSerializer(required=False)
    current_products = ProductSerializer(required=False, many=True)
    pickup_location_wishes = WaitingListPickupLocationWishSerializer(
        required=False, many=True
    )
    product_wishes = WaitingListProductWishSerializer(required=False, many=True)
    desired_start_date = serializers.DateField(required=False)
    number_of_coop_shares = serializers.IntegerField()
    comment = serializers.CharField()
    category = serializers.CharField(required=False)
    current_subscriptions = SubscriptionSerializer(many=True, required=False)
    link_sent_date = serializers.DateTimeField(required=False)
    link = serializers.URLField(required=False)
    payment_rhythm = serializers.CharField(required=False)
    can_be_fulfilled = serializers.BooleanField(required=False)
    delivery_address = StoredDeliveryAddressSerializer()


class PublicWaitingListEntryDetailsSerializer(serializers.Serializer):
    entry_id = serializers.CharField()
    link_key = serializers.CharField()
    member_already_exists = serializers.BooleanField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    email = serializers.EmailField()
    phone_number = serializers.CharField()
    street = serializers.CharField()
    street_2 = serializers.CharField()
    postcode = serializers.CharField()
    city = serializers.CharField()
    country = serializers.CharField()
    pseudonym = serializers.CharField(allow_blank=True)
    birthdate = serializers.DateField(required=False)
    account_owner = serializers.CharField(required=False)
    iban = serializers.CharField(required=False)
    pickup_location_wishes = PublicPickupLocationSerializer(required=False, many=True)
    hidden_pickup_location_wishes = PublicPickupLocationSerializer(many=True)
    product_wishes = PublicWaitingListProductWishSerializer(required=False, many=True)
    number_of_coop_shares = serializers.IntegerField()
    payment_rhythm = serializers.CharField(required=False)
    current_pickup_location = PublicPickupLocationSerializer(required=False)
    should_show_solidarity_step = serializers.BooleanField()


class OptionalWaitingListEntryDetailsSerializer(serializers.Serializer):
    entry = WaitingListEntryDetailsSerializer(required=False)


class WaitingListEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = WaitingListEntry
        fields = "__all__"


class WaitingListEntryUpdateSerializer(serializers.Serializer):
    id = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    email = serializers.EmailField()
    phone_number = serializers.CharField()
    street = serializers.CharField()
    street_2 = serializers.CharField(allow_blank=True)
    postcode = serializers.CharField()
    city = serializers.CharField()
    pickup_location_ids = serializers.ListField(child=serializers.CharField())
    shopping_cart = serializers.DictField(child=serializers.IntegerField())
    desired_start_date = serializers.DateField(required=False)
    comment = serializers.CharField(allow_blank=True)
    category = serializers.CharField(required=False, allow_blank=True)
    delivery_address = DeliveryAddressSerializer(required=False)


class PublicWaitingListEntryExistingMemberCreateSerializer(serializers.Serializer):
    pickup_location_ids = serializers.ListField(child=serializers.CharField())
    shopping_cart = serializers.DictField(child=serializers.IntegerField())
    member_id = serializers.CharField()


class PublicConfirmWaitingListEntryRequestSerializer(serializers.Serializer):
    association_deposit_amount = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        required=False,
        default=Decimal("0"),
        coerce_to_string=False,
    )
    association_deposit_payment_option = serializers.ChoiceField(
        choices=AssociationDepositPaymentOption.choices,
        default=AssociationDepositPaymentOption.ONCE,
    )
    entry_id = serializers.CharField()
    link_key = serializers.CharField()
    account_owner = serializers.CharField(allow_blank=True)
    iban = serializers.CharField(allow_blank=True)
    sepa_allowed = serializers.BooleanField()
    contract_accepted = serializers.BooleanField()
    number_of_coop_shares = serializers.IntegerField()
    pay_coop_shares_in_instalments = serializers.BooleanField(default=False)
    payment_rhythm = serializers.CharField()
    solidarity_contribution = serializers.FloatField()
    association_membership_type_id = serializers.CharField(allow_null=True)


class WaitingListLegalStatusSerializer(serializers.Serializer):
    legal_status = serializers.ChoiceField(choices=LEGAL_STATUS_OPTIONS)
