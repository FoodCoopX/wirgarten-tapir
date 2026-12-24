from django.db.models import Sum, F
from django.urls import reverse
from rest_framework import serializers

from tapir.associations.serializers import AssociationMembershipSerializer
from tapir.core.config import LEGAL_STATUS_OPTIONS
from tapir.core.serializers import SelectOptionSerializer
from tapir.deliveries.serializers import (
    JokerWordingSerializer,
    SubscriptionSerializer,
)
from tapir.payments.models import (
    MemberPaymentRhythm,
    MemberCredit,
    PaymentExportExclusionPeriod,
)
from tapir.payments.services.payment_type_label_getter import PaymentTypeLabelGetter
from tapir.payments.services.payment_export_exclusion_period_service import (
    PaymentExportExclusionPeriodService,
)
from tapir.pickup_locations.serializers import PublicPickupLocationSerializer
from tapir.solidarity_contribution.serializers import SolidarityContributionSerializer
from tapir.subscriptions.serializers import (
    CoopShareTransactionSerializer,
    MemberSerializer,
)
from tapir.wirgarten.models import Member, Payment, PaymentTransaction


class PaymentSerializer(serializers.ModelSerializer):
    amount = serializers.FloatField()
    type_label = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        exclude = ["association_deposit_transaction"]

    @staticmethod
    def get_type_label(instance: Payment) -> str:
        return PaymentTypeLabelGetter.get_label(instance.type)


class ExtendedPaymentSerializer(serializers.Serializer):
    payment = PaymentSerializer()
    subscriptions = SubscriptionSerializer(many=True)
    coop_share_transactions = CoopShareTransactionSerializer(many=True)
    solidarity_contributions = SolidarityContributionSerializer(many=True)
    delivery_charge_pickup_location = PublicPickupLocationSerializer(allow_null=True)
    delivery_dates = serializers.ListField(child=serializers.DateField())
    association_memberships = AssociationMembershipSerializer(many=True)
    number_of_instalments = serializers.IntegerField(allow_null=True)
    excluded_from_export = serializers.BooleanField()


class MemberCreditSerializer(serializers.ModelSerializer):
    class Meta:
        model = MemberCredit
        fields = [
            "id",
            "member",
            "amount",
            "purpose",
            "comment",
            "due_date",
            "settled_on",
        ]

    amount = serializers.FloatField()


class ExtendedMemberCreditSerializer(serializers.Serializer):
    credit = MemberCreditSerializer()
    member = MemberSerializer()
    member_url = serializers.URLField()
    mandate_ref = serializers.CharField()


class PaymentsHelpTextSettingsSerializer(serializers.Serializer):
    payment_due_day = serializers.IntegerField()
    payment_rhythm = serializers.ChoiceField(choices=MemberPaymentRhythm.Rhythm.choices)
    partial_month_proportional_mode_active = serializers.BooleanField()
    partial_month_proportional_start_date = serializers.DateField()
    joker_credits_enabled = serializers.BooleanField()
    joker_wording = JokerWordingSerializer()
    delivery_donation_enabled = serializers.BooleanField()
    export_exclusion_enabled = serializers.BooleanField()
    contact_email = serializers.CharField()
    legal_status = serializers.ChoiceField(choices=LEGAL_STATUS_OPTIONS)
    association_fee_waived_with_products = serializers.BooleanField()
    coop_share_instalment_amount = serializers.FloatField(allow_null=True)
    product_types_priced_per_delivery = serializers.ListField(
        child=serializers.CharField()
    )
    product_types_without_delivery = serializers.ListField(
        child=serializers.CharField()
    )


class PastPaymentsResponseSerializer(serializers.Serializer):
    payments = ExtendedPaymentSerializer(many=True)
    credits = MemberCreditSerializer(many=True)
    trial_period_enabled = serializers.BooleanField()


class FuturePaymentsResponseSerializer(PastPaymentsResponseSerializer):
    help_text_settings = PaymentsHelpTextSettingsSerializer()


class MemberPaymentRhythmSerializer(serializers.ModelSerializer):
    class Meta:
        model = MemberPaymentRhythm
        exclude = ["updated_at", "created_at"]


class MemberPaymentRhythmDataSerializer(serializers.Serializer):
    current_rhythm = serializers.CharField()
    date_of_next_rhythm_change = serializers.DateField()
    allowed_rhythms = serializers.DictField(child=serializers.CharField())
    rhythm_history = MemberPaymentRhythmSerializer(many=True)


class BaseMemberCreditSerializer(serializers.Serializer):
    """Shared fields and validation for credit create and update requests."""

    due_date = serializers.DateField(
        error_messages={
            "required": "Bitte geben Sie ein Datum an.",
            "invalid": "Bitte geben Sie ein gültiges Datum an (JJJJ-MM-TT).",
        }
    )
    amount = serializers.FloatField(
        error_messages={
            "required": "Bitte geben Sie einen Wert an.",
            "invalid": "Bitte geben Sie einen gültigen Betrag an.",
        }
    )
    purpose = serializers.CharField(
        error_messages={"required": "Bitte geben Sie einen Verwendungszweck an."},
    )
    comment = serializers.CharField(
        error_messages={"required": "Bitte geben Sie einen Kommentar an."},
    )

    @staticmethod
    def validate_amount(value: float) -> float:
        if value <= 0:
            raise serializers.ValidationError(
                "Der Wert einer Gutschrift muss größer als 0 sein."
            )
        return value


class MemberCreditCreateSerializer(BaseMemberCreditSerializer):
    member_id = serializers.CharField(
        error_messages={"required": "Bitte wählen Sie ein Mitglied aus."}
    )


class MemberCreditUpdateSerializer(BaseMemberCreditSerializer):
    credit_id = serializers.CharField()


class CabLoggedInUserChangeTargetsPaymentRhythmResponseSerializer(
    serializers.Serializer
):
    can_change = serializers.BooleanField()
    current_rhythm = serializers.CharField()


class MandateReferencePreviewResponseSerializer(serializers.Serializer):
    previews = serializers.DictField(child=serializers.CharField())
    error = serializers.CharField()


class PaymentIntendedUsePreviewResponseSerializer(serializers.Serializer):
    previews_new = serializers.ListField(child=serializers.CharField())
    previews_old = serializers.ListField(child=serializers.CharField())
    error = serializers.CharField()
    warning = serializers.CharField()
    tokens = serializers.ListField(child=serializers.CharField())
    payments = PaymentSerializer(many=True)
    members = MemberSerializer(many=True)


class JokerCreditIntendedUsePreviewResponseSerializer(serializers.Serializer):
    previews_new = serializers.ListField(child=serializers.CharField())
    previews_old = serializers.ListField(child=serializers.CharField())
    error = serializers.CharField()
    warning = serializers.CharField()
    tokens = serializers.ListField(child=serializers.CharField())
    credits = serializers.ListSerializer(child=serializers.FloatField())
    members = MemberSerializer(many=True)


class PaymentTransactionSerializer(serializers.ModelSerializer):
    type_label = serializers.SerializerMethodField()
    payments_count = serializers.SerializerMethodField()
    payments_sum = serializers.SerializerMethodField()
    excluded_payments_count = serializers.SerializerMethodField()
    excluded_payments_sum = serializers.SerializerMethodField()
    csv_download_url = serializers.SerializerMethodField()
    xml_download_url = serializers.SerializerMethodField()

    class Meta:
        model = PaymentTransaction
        fields = "__all__"

    @staticmethod
    def get_type_label(instance: PaymentTransaction) -> str:
        return PaymentTypeLabelGetter.get_label(instance.type)

    @staticmethod
    def get_payments_count(transaction: PaymentTransaction) -> int:
        return transaction.payment_set.filter(excluded_from_export=False).count()

    @staticmethod
    def get_payments_sum(transaction: PaymentTransaction) -> float:
        return (
            transaction.payment_set.filter(excluded_from_export=False).aggregate(
                amount_sum=Sum(F("amount"))
            )["amount_sum"]
            or 0
        )

    @staticmethod
    def get_excluded_payments_count(transaction: PaymentTransaction) -> int:
        return transaction.payment_set.filter(excluded_from_export=True).count()

    @staticmethod
    def get_excluded_payments_sum(transaction: PaymentTransaction) -> float:
        return (
            transaction.payment_set.filter(excluded_from_export=True).aggregate(
                amount_sum=Sum(F("amount"))
            )["amount_sum"]
            or 0
        )

    @staticmethod
    def get_csv_download_url(transaction: PaymentTransaction) -> str:
        return reverse(
            "wirgarten:exported_files_download", args=[transaction.csv_file_id]
        )

    @staticmethod
    def get_xml_download_url(transaction: PaymentTransaction) -> str:
        if transaction.xml_file_id is None:
            return ""
        return reverse(
            "wirgarten:exported_files_download", args=[transaction.xml_file_id]
        )


class PaymentListSerializer(serializers.Serializer):
    # In PaymentTransactionDetailsSerializer, if we set directly
    # payments_by_mandate_ref = serializers.DictField(child=PaymentSerializer(many=True))
    # then the deserialization on the frontend size doesn't work
    payments = PaymentSerializer(many=True)


class PaymentTransactionDetailsSerializer(serializers.Serializer):
    payments_by_mandate_ref = serializers.DictField(child=PaymentListSerializer())
    members_by_mandate_ref = serializers.DictField(child=MemberSerializer())
    intended_use_by_mandate_ref = serializers.DictField(child=serializers.CharField())


class MemberNeedingBankingDataSerializer(serializers.ModelSerializer):
    class Meta:
        model = Member
        fields = [
            "member_no",
            "first_name",
            "last_name",
            "email",
            "phone_number",
            "member_url",
        ]

    member_url = serializers.SerializerMethodField()

    @staticmethod
    def get_member_url(member: Member) -> str:
        return member.get_absolute_url()


class PaymentExportExclusionPeriodSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentExportExclusionPeriod
        fields = ["id", "start_date", "end_date", "comment"]


class PaymentExportExclusionPeriodCreateRequestSerializer(serializers.Serializer):
    member_id = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField(allow_null=True)
    comment = serializers.CharField(allow_blank=True)


class PaymentExportExclusionPeriodUpdateRequestSerializer(serializers.Serializer):
    period_id = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField(allow_null=True)
    comment = serializers.CharField(allow_blank=True)


class PaymentExportExclusionPeriodOverviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentExportExclusionPeriod
        fields = [
            "id",
            "start_date",
            "end_date",
            "comment",
            "member_no",
            "first_name",
            "last_name",
            "member_url",
            "is_active",
        ]

    member_no = serializers.IntegerField(source="member.member_no", allow_null=True)
    first_name = serializers.CharField(source="member.first_name")
    last_name = serializers.CharField(source="member.last_name")
    member_url = serializers.SerializerMethodField()
    is_active = serializers.SerializerMethodField()

    @staticmethod
    def get_member_url(period: PaymentExportExclusionPeriod) -> str:
        return period.member.get_absolute_url()

    def get_is_active(self, period: PaymentExportExclusionPeriod) -> bool:
        return PaymentExportExclusionPeriodService.is_date_within_period(
            period=period, reference_date=self.context["today"]
        )


class PaymentListDocumentReferenceSerializer(serializers.Serializer):
    """A document that bills (invoice) or corrects (credit note) the listed payment."""

    id = serializers.CharField()
    number = serializers.CharField(allow_null=True)
    url = serializers.CharField()


class PaymentListContractLinkSerializer(serializers.Serializer):
    label = serializers.CharField(allow_null=True)
    url = serializers.CharField()


class PaymentListCreditSerializer(serializers.Serializer):
    id = serializers.CharField()
    due_date = serializers.DateField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    purpose = serializers.CharField(allow_blank=True)
    comment = serializers.CharField(allow_blank=True)


class PaymentListRowSerializer(serializers.Serializer):
    payment_id = serializers.CharField()
    member_display_name = serializers.CharField()
    member_url = serializers.CharField()
    due_date = serializers.DateField()
    export_month = serializers.CharField(allow_null=True)
    range_start = serializers.DateField(allow_null=True)
    range_end = serializers.DateField(allow_null=True)
    type_label = serializers.CharField()
    purpose = serializers.CharField(allow_blank=True)
    comment = serializers.CharField(allow_blank=True)
    invoices = PaymentListDocumentReferenceSerializer(many=True)
    credit_notes = PaymentListDocumentReferenceSerializer(many=True)
    invoice_total = serializers.DecimalField(max_digits=12, decimal_places=2)
    credit_total = serializers.DecimalField(max_digits=12, decimal_places=2)
    status = serializers.CharField()
    status_label = serializers.CharField()
    mandate_reference = serializers.CharField(allow_null=True)
    contract_links = PaymentListContractLinkSerializer(many=True)
    # A payment is part of an export once it belongs to a transaction; the credit actions of the
    # payouts tab only work while that is not the case.
    exported = serializers.BooleanField()
    has_credit_note = serializers.BooleanField()
    credit = PaymentListCreditSerializer(allow_null=True)


class PaymentListPageSerializer(serializers.Serializer):
    count = serializers.IntegerField()
    results = PaymentListRowSerializer(many=True)
    payment_sum = serializers.DecimalField(max_digits=12, decimal_places=2)
    payout_sum = serializers.DecimalField(max_digits=12, decimal_places=2)
    invoices_enabled = serializers.BooleanField()


class PaymentListConfigSerializer(serializers.Serializer):
    invoices_enabled = serializers.BooleanField()
    today = serializers.DateField()
    members = SelectOptionSerializer(many=True)
    periods = SelectOptionSerializer(many=True)
    months = SelectOptionSerializer(many=True)
    years = SelectOptionSerializer(many=True)
    types = SelectOptionSerializer(many=True)
    statuses = SelectOptionSerializer(many=True)
