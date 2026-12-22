from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from tapir.associations.models import AssociationDepositPaymentOption

from tapir.associations.serializers import (
    AssociationMembershipTypeSerializer,
    PublicAssociationDepositSettingsSerializer,
)
from tapir.core.config import LEGAL_STATUS_OPTIONS
from tapir.bestell_wizard.services.growing_period_choice_builder import (
    GrowingPeriodChoice,
)
from tapir.pickup_locations.serializers import (
    DeliveryAddressSerializer,
    PublicPickupLocationSerializer,
)
from tapir.products.serializers import PublicProductTypeSerializer
from tapir.solidarity_contribution.config import (
    OPTIONS_BESTELL_WIZARD_SOLIDARITY_STEP_POSITION,
)
from tapir.wirgarten.models import OrderFeedback


class PersonalDataSerializer(serializers.Serializer):
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    email = serializers.EmailField()
    phone_number = serializers.CharField(allow_blank=True)
    street = serializers.CharField()
    street_2 = serializers.CharField(allow_blank=True)
    postcode = serializers.CharField()
    city = serializers.CharField()
    country = serializers.CharField()
    account_owner = serializers.CharField(allow_blank=True)
    iban = serializers.CharField(allow_blank=True)
    pseudonym = serializers.CharField(allow_blank=True, default="", max_length=150)


class BestellWizardConfirmOrderRequestSerializer(serializers.Serializer):
    # map of productId -> quantity ordered
    shopping_cart_order = serializers.DictField(child=serializers.IntegerField())
    shopping_cart_waiting_list = serializers.DictField(child=serializers.IntegerField())
    personal_data = PersonalDataSerializer()
    sepa_allowed = serializers.BooleanField()
    contract_accepted = serializers.BooleanField()
    statute_accepted = serializers.BooleanField()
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
    number_of_coop_shares = serializers.IntegerField()
    pay_coop_shares_in_instalments = serializers.BooleanField(default=False)
    pickup_location_ids = serializers.ListField(child=serializers.CharField())
    student_status_enabled = serializers.BooleanField()
    payment_rhythm = serializers.CharField()
    become_member_now = serializers.BooleanField(allow_null=True)
    privacy_policy_read = serializers.BooleanField()
    cancellation_policy_read = serializers.BooleanField()
    growing_period_id = serializers.CharField()
    solidarity_contribution = serializers.FloatField()
    distribution_channels = serializers.ListField(child=serializers.CharField())
    feedback = serializers.CharField(allow_blank=True, required=False)
    association_membership_type_id = serializers.CharField(
        required=False, allow_blank=True
    )
    delivery_address = DeliveryAddressSerializer(required=False)


class BestellWizardStringsSerializer(serializers.Serializer):
    step1a_title = serializers.CharField()
    step1a_text = serializers.CharField()
    step1b_title = serializers.CharField()
    step1b_text = serializers.CharField()
    step2_title = serializers.CharField()
    step2_text = serializers.CharField()
    step3_title = serializers.CharField()
    step3_text = serializers.CharField()
    step3_supporting_membership_name = serializers.CharField()
    step3_supporting_membership_help_text = serializers.CharField()
    step3b_title = serializers.CharField()
    step3b_text = serializers.CharField()
    step4b_waiting_list_modal_title = serializers.CharField()
    step4b_waiting_list_modal_text = serializers.CharField()
    step4b_base_price_label = serializers.CharField()
    step4d_title = serializers.CharField()
    step4d_text = serializers.CharField()
    step4d_text_supporting_member = serializers.CharField()
    step5a_title = serializers.CharField()
    step5a_text = serializers.CharField()
    step5b_title = serializers.CharField()
    step5b_home_delivery_title = serializers.CharField()
    step5c_title = serializers.CharField()
    step5c_text = serializers.CharField()
    home_delivery_choice_text = serializers.CharField()
    step6a_title = serializers.CharField()
    step6a_text = serializers.CharField()
    step6b_title = serializers.CharField()
    step6b_text = serializers.CharField()
    step6b_checkbox_statute_associations = serializers.CharField()
    step6c_checkbox_statute = serializers.CharField()
    step6c_checkbox_commitment = serializers.CharField()
    step6c_title = serializers.CharField()
    step6c_text = serializers.CharField()
    step8_title = serializers.CharField()
    step8_text = serializers.CharField()
    step9_title = serializers.CharField()
    step9_payment_rhythm_modal_text = serializers.CharField()
    step10_title = serializers.CharField()
    step10_title_waiting_list = serializers.CharField()
    step10_flag_student = serializers.CharField()
    step10_text_student = serializers.CharField()
    step_10_single_product_type_hint = serializers.CharField()
    step11_title = serializers.CharField()
    step11_privacy_policy_label = serializers.CharField()
    step11_privacy_policy_text = serializers.CharField()
    step11_revocation_label = serializers.CharField()
    step11_revocation_text = serializers.CharField()
    step12_title = serializers.CharField()
    step13_title = serializers.CharField()
    step13_text = serializers.CharField()
    step14_title = serializers.CharField()
    step14_text = serializers.CharField()
    step14b_title = serializers.CharField()
    step14b_text = serializers.CharField()
    step14_back_to_website_button_text = serializers.CharField()
    privacy_policy_url = serializers.URLField()
    label_student_checkbox = serializers.CharField()
    student_checkbox_explanation_text = serializers.CharField()
    pickup_location_label = serializers.CharField()


class BestellWizardImagesSerializer(serializers.Serializer):
    step1_background_image = serializers.URLField()
    step2_background_image = serializers.URLField()
    step3_background_image = serializers.URLField()
    step4d_background_image = serializers.URLField()
    step5_background_image = serializers.URLField()
    step6_background_image = serializers.URLField()
    step8_background_image = serializers.URLField()
    step8b_delivery_area_image = serializers.URLField()
    step9_background_image = serializers.URLField()
    step10_background_image = serializers.URLField()
    step11_background_image = serializers.URLField()
    step12_background_image = serializers.URLField()
    step13_background_image = serializers.URLField()
    step14_background_image = serializers.URLField()


class BestellWizardGrowingPeriodChoiceSerializer(serializers.Serializer):
    id = serializers.CharField(source="growing_period.id")
    start_date = serializers.DateField(source="growing_period.start_date")
    end_date = serializers.DateField(source="growing_period.end_date")
    contract_start_date = serializers.DateField()
    product_types = serializers.SerializerMethodField()
    product_type_ids_that_are_already_at_capacity = serializers.ListField(
        child=serializers.CharField()
    )
    product_ids_that_are_already_at_capacity = serializers.ListField(
        child=serializers.CharField()
    )
    pickup_locations = serializers.SerializerMethodField()
    solidarity_contribution_minimum = serializers.FloatField()

    @extend_schema_field(PublicProductTypeSerializer(many=True))
    def get_product_types(self, growing_period_choice: GrowingPeriodChoice):
        return PublicProductTypeSerializer(
            growing_period_choice.product_types,
            many=True,
            context={
                **self.context,
                "reference_date": growing_period_choice.contract_start_date,
            },
        ).data

    @extend_schema_field(PublicPickupLocationSerializer(many=True))
    def get_pickup_locations(self, growing_period_choice: GrowingPeriodChoice):
        return PublicPickupLocationSerializer(
            growing_period_choice.pickup_locations,
            many=True,
            context={
                **self.context,
                "reference_date_for_delivery_charge": growing_period_choice.contract_start_date,
            },
        ).data


class BestellWizardBaseDataResponseSerializer(serializers.Serializer):
    association_deposit = PublicAssociationDepositSettingsSerializer()
    price_of_a_share = serializers.FloatField()
    coop_min_shares = serializers.IntegerField()
    coop_share_instalments_enabled = serializers.BooleanField()
    coop_share_instalment_amount = serializers.FloatField()
    theme = serializers.CharField()
    allow_investing_membership = serializers.BooleanField()
    association_membership_types = AssociationMembershipTypeSerializer(many=True)
    force_waiting_list = serializers.BooleanField()
    intro_enabled = serializers.BooleanField()
    student_status_allowed = serializers.BooleanField()
    phone_number_required = serializers.BooleanField()
    pseudonym_enabled = serializers.BooleanField()
    show_coop_content = serializers.BooleanField()
    label_checkbox_sepa_mandat = serializers.CharField()
    explanation_checkbox_sepa_mandat = serializers.CharField()
    label_checkbox_contract_policy = serializers.CharField()
    explanation_checkbox_contract_policy = serializers.CharField()
    trial_period_length_in_weeks = serializers.IntegerField()
    payment_rhythm_choices = serializers.DictField(child=serializers.CharField())
    default_payment_rhythm = serializers.CharField()
    coop_statute_link = serializers.CharField()
    organization_name = serializers.CharField()
    logo_url = serializers.URLField()
    contact_mail_address = serializers.EmailField()
    website_url = serializers.CharField(allow_blank=True)
    distribution_channels = serializers.DictField(child=serializers.CharField())
    solidarity_contribution_choices = serializers.ListField(
        child=serializers.CharField()
    )
    solidarity_contribution_default = serializers.FloatField()
    feedback_step_enabled = serializers.BooleanField()
    growing_period_choices = BestellWizardGrowingPeriodChoiceSerializer(many=True)
    solidarity_step_position = serializers.ChoiceField(
        choices=OPTIONS_BESTELL_WIZARD_SOLIDARITY_STEP_POSITION
    )
    legal_status = serializers.ChoiceField(choices=LEGAL_STATUS_OPTIONS)
    associations_allow_investing_membership = serializers.BooleanField()
    strings = BestellWizardStringsSerializer()
    images = BestellWizardImagesSerializer()
    debug = serializers.BooleanField()


class BestellWizardOrderEvaluationRequestSerializer(serializers.Serializer):
    shopping_cart = serializers.DictField(child=serializers.IntegerField())
    growing_period_id = serializers.CharField()


class BestellWizardOrderEvaluationResponseSerializer(serializers.Serializer):
    ids_of_product_types_over_capacity = serializers.ListField(
        child=serializers.CharField()
    )
    ids_of_products_over_capacity = serializers.ListField(child=serializers.CharField())
    pickup_location_ids_with_enough_capacity_for_order = serializers.ListField(
        child=serializers.CharField()
    )
    delivery_date_by_pickup_location_id_and_product_type_id = serializers.DictField(
        child=serializers.DictField(child=serializers.DateField())
    )


class OrderFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderFeedback
        fields = [
            "id",
            "created_at",
            "feedback_text",
            "first_name",
            "last_name",
            "email",
            "phone_number",
            "member_url",
        ]

    first_name = serializers.SerializerMethodField()
    last_name = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()
    phone_number = serializers.SerializerMethodField()
    member_url = serializers.SerializerMethodField()

    @staticmethod
    def get_first_name(feedback: OrderFeedback) -> str:
        return (feedback.member or feedback.waiting_list_entry).first_name

    @staticmethod
    def get_last_name(feedback: OrderFeedback) -> str:
        return (feedback.member or feedback.waiting_list_entry).last_name

    @staticmethod
    def get_email(feedback: OrderFeedback) -> str:
        return (feedback.member or feedback.waiting_list_entry).email

    @staticmethod
    def get_phone_number(feedback: OrderFeedback) -> str:
        if not feedback.member:
            return ""
        return str(feedback.member.phone_number or "")

    @staticmethod
    def get_member_url(feedback: OrderFeedback) -> str | None:
        return feedback.member.get_absolute_url() if feedback.member else None
