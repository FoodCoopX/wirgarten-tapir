import datetime

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from tapir.core.config import LEGAL_STATUS_OPTIONS
from tapir.core.serializers import SelectOptionSerializer
from tapir.deliveries.serializers import (
    SubscriptionSerializer,
)
from tapir.pickup_locations.serializers import (
    DeliveryAddressSerializer,
    PickupLocationSerializer,
)
from tapir.products.serializers import (
    PublicProductTypeSerializer,
    ProductTypeSerializer,
    ProductSerializer,
)
from tapir.solidarity_contribution.serializers import SolidarityContributionSerializer
from tapir.subscriptions.config import NOTICE_PERIOD_UNIT_OPTIONS
from tapir.subscriptions.services.renewal_cancellation_status_provider import (
    RenewalCancellationStatusProvider,
)
from tapir.subscriptions.services.subscription_change_week_to_date_converter import (
    SubscriptionChangeWeekToDateConverter,
)
from tapir.subscriptions.services.subscription_date_change_applier import (
    SubscriptionDateChangeApplier,
)
from tapir.subscriptions.services.subscription_price_calculator import (
    SubscriptionPriceCalculator,
)
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.wirgarten.models import (
    Member,
    CoopShareTransaction,
    Subscription,
    SubscriptionChangeLogEntry,
)
from tapir.wirgarten.utils import get_today
from tapir.subscriptions.services.admin_subscription_change_member_data_builder import (
    AdminSubscriptionChangeMemberDataBuilder,
)


class ProductForCancellationSerializer(serializers.Serializer):
    product = ProductSerializer(read_only=True)
    is_in_trial = serializers.BooleanField()
    cancellation_date = serializers.DateField()
    last_day_to_give_notice = serializers.DateField()
    date_limit_for_trial_cancellation = serializers.DateField(required=False)
    notice_period_duration = serializers.IntegerField()
    notice_period_unit = serializers.ChoiceField(choices=NOTICE_PERIOD_UNIT_OPTIONS)
    post_trial_subscription_end_date = serializers.DateField()


class SolidarityContributionCancellationDataSerializer(serializers.Serializer):
    exists = serializers.BooleanField()
    is_in_trial = serializers.BooleanField()
    is_negative = serializers.BooleanField()
    cancellation_date = serializers.DateField()


class CancellationDataSerializer(serializers.Serializer):
    can_cancel_coop_membership = serializers.BooleanField()
    can_cancel_association_membership = serializers.BooleanField()
    subscribed_products = ProductForCancellationSerializer(many=True)
    solidarity_contribution_data = SolidarityContributionCancellationDataSerializer()
    legal_status = serializers.ChoiceField(choices=LEGAL_STATUS_OPTIONS)
    default_cancellation_reasons = serializers.ListField(child=serializers.CharField())
    show_trial_period_help_text = serializers.BooleanField()
    trial_period_duration = serializers.IntegerField()
    trial_period_is_flexible = serializers.BooleanField()


class CancelSubscriptionsViewResponseSerializer(serializers.Serializer):
    subscriptions_cancelled = serializers.BooleanField()
    errors = serializers.ListField(child=serializers.CharField())


class MemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = Member
        exclude = ["groups", "user_permissions"]


class CancelledSubscriptionSerializer(serializers.Serializer):
    subscription = SubscriptionSerializer()
    member = MemberSerializer()
    pickup_location = PickupLocationSerializer()
    cancellation_type = serializers.CharField()
    show_warning = serializers.BooleanField()


class SubscriptionChangeSerializer(serializers.Serializer):
    product_type = ProductTypeSerializer()
    subscription_cancellations = SubscriptionSerializer(many=True)
    subscription_creations = SubscriptionSerializer(many=True)


class CoopShareTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CoopShareTransaction
        fields = "__all__"


class SubscriptionChangeLogEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionChangeLogEntry
        fields = "__all__"


class MemberDataToConfirmSerializer(serializers.Serializer):
    member = MemberSerializer()
    member_profile_url = serializers.CharField()
    pickup_location = PickupLocationSerializer()
    subscription_cancellations = SubscriptionSerializer(many=True)
    subscription_creations = SubscriptionSerializer(many=True)
    subscription_changes = SubscriptionChangeSerializer(many=True)
    subscription_deletions = SubscriptionChangeLogEntrySerializer(many=True)
    show_warning = serializers.BooleanField()
    cancellation_types = serializers.ListField(child=serializers.CharField())
    share_purchases = CoopShareTransactionSerializer(many=True)
    solidarity_contributions = SolidarityContributionSerializer(many=True)
    fingerprint = serializers.CharField()


class OrderConfirmationResponseSerializer(serializers.Serializer):
    order_confirmed = serializers.BooleanField()
    error = serializers.CharField(allow_null=True)
    redirect_url = serializers.CharField(required=False)


class PublicSubscriptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subscription
        fields = [
            "product_name",
            "product_id",
            "product_type",
            "quantity",
            "start_date",
            "end_date",
            "monthly_price",
            "id",
        ]

    monthly_price = serializers.SerializerMethodField()
    product_name = serializers.SerializerMethodField()
    product_type = serializers.SerializerMethodField()

    @staticmethod
    def get_monthly_price(subscription: Subscription) -> float:
        cache = {}
        return float(
            SubscriptionPriceCalculator.get_monthly_price(
                subscription=subscription,
                reference_date=get_today(cache=cache),
                cache=cache,
            )
        )

    @staticmethod
    def get_product_name(subscription: Subscription) -> str:
        return subscription.product.name

    @staticmethod
    def get_product_type_name(subscription: Subscription) -> str:
        return subscription.product.type.name

    @extend_schema_field(PublicProductTypeSerializer)
    def get_product_type(self, subscription: Subscription):
        return PublicProductTypeSerializer(
            subscription.product.type, context=self.context
        ).data


class UpdateSubscriptionsRequestSerializer(serializers.Serializer):
    member_id = serializers.CharField()
    product_type_id = serializers.CharField()
    shopping_cart = serializers.DictField(child=serializers.IntegerField())
    sepa_allowed = serializers.BooleanField()
    cancellation_policy_read = serializers.BooleanField()
    pickup_location_id = serializers.CharField(required=False)
    growing_period_id = serializers.CharField()
    account_owner = serializers.CharField(allow_blank=True)
    iban = serializers.CharField(allow_blank=True)
    payment_rhythm = serializers.CharField(required=False)
    delivery_address = DeliveryAddressSerializer(required=False)


class CancelSubscriptionsRequestSerializer(serializers.Serializer):
    member_id = serializers.CharField()
    product_ids = serializers.ListField(child=serializers.CharField(), required=False)
    cancel_coop_membership = serializers.BooleanField()
    cancel_association_membership = serializers.BooleanField()
    cancellation_reasons = serializers.ListField(
        child=serializers.CharField(), required=False
    )
    custom_cancellation_reason = serializers.CharField(required=False)
    cancel_solidarity_contribution = serializers.BooleanField()


class MemberSubscriptionDataSerializer(serializers.Serializer):
    product_types = PublicProductTypeSerializer(many=True)
    subscriptions = PublicSubscriptionSerializer(many=True)
    bestell_wizard_url_template = serializers.URLField()
    members_can_reduce_size = serializers.BooleanField()
    is_supporting_member_at_next_contract_start = serializers.BooleanField()
    next_contract_start_date = serializers.DateField(allow_null=True)
    next_non_supporting_membership_start_date = serializers.DateField(allow_null=True)


class SubscriptionDateChangeRequestSerializer(serializers.Serializer):
    subscription_id = serializers.CharField()
    action = serializers.ChoiceField(choices=SubscriptionDateChangeApplier.ACTIONS)
    date = serializers.DateField(required=False, allow_null=True)
    update_other_contracts = serializers.BooleanField()


class ConvertWeekToDateForSubscriptionChangeRequestSerializer(serializers.Serializer):
    subscription_id = serializers.CharField()
    week = serializers.IntegerField()
    boundary = serializers.ChoiceField(
        choices=SubscriptionChangeWeekToDateConverter.BOUNDARIES
    )


class ConvertWeekToDateForSubscriptionChangeResponseSerializer(serializers.Serializer):
    date = serializers.DateField(allow_null=True)
    error = serializers.CharField(allow_null=True)


class MemberChangesSelectionSerializer(serializers.Serializer):
    member_id = serializers.CharField()
    fingerprint = serializers.CharField()


class ConfirmMemberChangesRequestSerializer(serializers.Serializer):
    members = MemberChangesSelectionSerializer(many=True)


class RevokeMemberChangesRequestSerializer(serializers.Serializer):
    members = MemberChangesSelectionSerializer(many=True)
    put_on_waiting_list = serializers.BooleanField()


class SubscriptionPriceOverrideChangeRequestSerializer(serializers.Serializer):
    subscription_id = serializers.CharField()
    price_override = serializers.FloatField(allow_null=True)
    price_mode = serializers.CharField(required=False)

    def validate_price_mode(self, value: str) -> str:
        allowed = {
            Subscription.PriceMode.STANDARD,
            Subscription.PriceMode.CUSTOM,
            Subscription.PriceMode.FREE,
        }
        if value not in allowed:
            raise serializers.ValidationError(
                "Dieser Preis-Modus wird von der Bietrunde gesetzt und ist hier nicht wählbar."
            )
        return value


class SubscriptionDetailsSerializer(SubscriptionSerializer):
    is_in_trial = serializers.SerializerMethodField()
    default_trial_end_date = serializers.SerializerMethodField()
    effective_trial_end_date = serializers.SerializerMethodField()
    renewal_cancellation_status = serializers.SerializerMethodField()
    renewal_start_date = serializers.SerializerMethodField()
    growing_period_start_date = serializers.DateField(
        source="period.start_date", read_only=True
    )
    growing_period_end_date = serializers.DateField(
        source="period.end_date", read_only=True
    )

    def get_is_in_trial(self, subscription) -> bool:
        cache = self.context["cache"]
        return TrialPeriodManager.is_contract_in_trial(subscription, cache=cache)

    def get_default_trial_end_date(self, subscription):
        cache = self.context["cache"]
        return TrialPeriodManager.get_last_day_of_trial_period_by_weeks(
            subscription, cache=cache
        )

    def get_effective_trial_end_date(self, subscription):
        cache = self.context["cache"]
        return TrialPeriodManager.get_last_day_of_trial_period(
            subscription, cache=cache
        )

    @extend_schema_field(
        serializers.ChoiceField(choices=RenewalCancellationStatusProvider.STATUSES)
    )
    def get_renewal_cancellation_status(self, subscription: Subscription) -> str:
        return RenewalCancellationStatusProvider.get_status(
            subscription=subscription, cache=self.context["cache"]
        )

    @extend_schema_field(serializers.DateField(allow_null=True))
    def get_renewal_start_date(
        self, subscription: Subscription
    ) -> datetime.date | None:
        renewal = RenewalCancellationStatusProvider.get_renewal(
            subscription=subscription, cache=self.context["cache"]
        )
        return None if renewal is None else renewal.start_date


class SubscriptionTrialChangeRequestSerializer(serializers.Serializer):
    subscription_id = serializers.CharField()
    trial_disabled = serializers.BooleanField()
    trial_end_date_override = serializers.DateField(allow_null=True, required=False)


class AdminSubscriptionChangeMemberSummarySerializer(serializers.Serializer):
    id = serializers.CharField()
    display_name = serializers.CharField()
    member_number = serializers.CharField(allow_null=True)


class AdminSubscriptionChangeSubscriptionUnitSerializer(serializers.Serializer):
    subscription_id = serializers.CharField()
    unit_number = serializers.IntegerField()
    product_type_id = serializers.CharField()
    product_type_name = serializers.CharField()
    product_id = serializers.CharField()
    product_name = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    status = serializers.ChoiceField(
        choices=AdminSubscriptionChangeMemberDataBuilder.STATUSES
    )
    price_category = serializers.ChoiceField(
        choices=AdminSubscriptionChangeMemberDataBuilder.PRICE_CATEGORIES
    )


class AdminSubscriptionChangePrerequisitesStatusSerializer(serializers.Serializer):
    pickup_location_name = serializers.CharField(allow_null=True)
    has_banking_data = serializers.BooleanField()


class AdminSubscriptionChangeMemberDataSerializer(serializers.Serializer):
    member = AdminSubscriptionChangeMemberSummarySerializer()
    subscription_units = AdminSubscriptionChangeSubscriptionUnitSerializer(many=True)
    prerequisites = AdminSubscriptionChangePrerequisitesStatusSerializer()
    payment_rhythm_label = serializers.CharField()


class AdminStartDateOptionSerializer(serializers.Serializer):
    date = serializers.DateField(allow_null=True)
    enabled = serializers.BooleanField()


class AdminStartDateWeekOptionSerializer(serializers.Serializer):
    date = serializers.DateField()
    is_before_next_possible_start = serializers.BooleanField()
    has_no_delivery = serializers.BooleanField()


class AdminStartDateOptionsSerializer(serializers.Serializer):
    next_possible_start = AdminStartDateOptionSerializer()
    weeks = AdminStartDateWeekOptionSerializer(many=True)
    next_period_start = AdminStartDateOptionSerializer()


class SubscriptionPrerequisitesInputSerializer(serializers.Serializer):
    pickup_location_id = serializers.CharField(required=False, allow_null=True)
    account_owner = serializers.CharField(allow_blank=True)
    iban = serializers.CharField(allow_blank=True)
    sepa_mandate_confirmed = serializers.BooleanField()


class AdminSizeChangeSerializer(serializers.Serializer):
    member_id = serializers.CharField()
    subscription_id = serializers.CharField()
    new_product_id = serializers.CharField()
    change_date = serializers.DateField()
    prerequisites = SubscriptionPrerequisitesInputSerializer()


class AdminSubscriptionAdditionSerializer(serializers.Serializer):
    member_id = serializers.CharField()
    product_id = serializers.CharField()
    quantity = serializers.IntegerField()
    start_date = serializers.DateField()
    prerequisites = SubscriptionPrerequisitesInputSerializer()


class SubscriptionListRowSerializer(serializers.Serializer):
    id = serializers.CharField()
    member_id = serializers.CharField()
    member_number = serializers.CharField(allow_null=True)
    member_name = serializers.CharField()
    member_email = serializers.CharField()
    created_at = serializers.DateTimeField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    cancelled_at = serializers.DateTimeField(allow_null=True)
    trial_end_date = serializers.DateField(allow_null=True)
    trial_disabled = serializers.BooleanField()
    product_type_name = serializers.CharField()
    product_name = serializers.CharField()
    quantity = serializers.IntegerField()
    monthly_price = serializers.FloatField()
    price_overridden = serializers.BooleanField()
    pickup_location_name = serializers.CharField(allow_null=True)


class SubscriptionListPageSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    quantity_sum = serializers.IntegerField()
    filtered_member = AdminSubscriptionChangeMemberSummarySerializer(allow_null=True)
    results = SubscriptionListRowSerializer(many=True)


class ProductSelectOptionSerializer(serializers.Serializer):
    id = serializers.CharField()
    label = serializers.CharField()
    product_type_id = serializers.CharField()


class SubscriptionListConfigSerializer(serializers.Serializer):
    default_period_id = serializers.CharField(allow_null=True)
    periods = SelectOptionSerializer(many=True)
    pickup_locations = SelectOptionSerializer(many=True)
    product_types = SelectOptionSerializer(many=True)
    products = ProductSelectOptionSerializer(many=True)
    membership_types = SelectOptionSerializer(many=True)
    price_modes = SelectOptionSerializer(many=True)
    trial_period_enabled = serializers.BooleanField()
