from django.conf import settings
from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.contrib.staticfiles.storage import staticfiles_storage
from django.templatetags.static import static
from django.views.generic import TemplateView
from drf_spectacular.utils import extend_schema, OpenApiParameter
from rest_framework import permissions
from rest_framework.generics import ListAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from tapir.mail.triggers.transactional_trigger import TransactionalTriggerData

from tapir.accounts.services.email_normaliser import EmailNormaliser
from tapir.associations.services.association_deposit_policy import (
    AssociationDepositPolicy,
)
from tapir.associations.models import AssociationMembershipType
from tapir.bestell_wizard.serializers import (
    BestellWizardConfirmOrderRequestSerializer,
    BestellWizardBaseDataResponseSerializer,
    BestellWizardOrderEvaluationRequestSerializer,
    BestellWizardOrderEvaluationResponseSerializer,
    OrderFeedbackSerializer,
)
from tapir.bestell_wizard.services.first_delivery_dates_provider import (
    FirstDeliveryDatesProvider,
)
from tapir.bestell_wizard.services.growing_period_choice_builder import (
    GrowingPeriodChoiceBuilder,
)
from tapir.bestell_wizard.services.bestell_wizard_order_fulfiller import (
    BestellWizardOrderFulfiller,
)
from tapir.bestell_wizard.services.bestell_wizard_order_validator import (
    BestellWizardOrderValidator,
)
from tapir.bestell_wizard.services.products_over_capacity_for_order_provider import (
    ProductsOverCapacityForOrderProvider,
)
from tapir.bestell_wizard.services.questionnaire_source_service import (
    QuestionnaireSourceService,
)
from tapir.configuration.parameter import get_parameter_value
from tapir.generic_exports.permissions import HasCoopViewPermission
from tapir.pickup_locations.services.pickup_locations_with_enough_capacity_provider import (
    PickupLocationsWithEnoughCapacityProvider,
)
from tapir.coop.services.member_needs_banking_data_checker import (
    MemberNeedsBankingDataChecker,
)
from tapir.coop.services.personal_data_validator import PersonalDataValidator
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.pickup_locations.services.member_delivery_address_getter import (
    DeliveryAddressInput,
)
from tapir.solidarity_contribution.services.solidarity_validator import (
    SolidarityValidator,
)
from tapir.subscriptions.serializers import (
    OrderConfirmationResponseSerializer,
)
from tapir.subscriptions.services.contract_start_date_calculator import (
    ContractStartDateCalculator,
)
from tapir.subscriptions.services.growing_period_choice_provider import (
    GrowingPeriodChoiceProvider,
)
from tapir.subscriptions.services.tapir_order_builder import TapirOrderBuilder
from tapir.waiting_list.services.waiting_list_entry_confirmation_email_sender import (
    WaitingListEntryConfirmationEmailSender,
)
from tapir.waiting_list.services.waiting_list_entry_creator import (
    WaitingListEntryCreator,
)
from tapir.waiting_list.services.waiting_list_entry_validator import (
    WaitingListEntryValidator,
)
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import OrderFeedback
from tapir.wirgarten.models import (
    WaitingListEntry,
    Member,
    GrowingPeriod,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import (
    get_today,
    legal_status_is_cooperative,
    check_permission_or_self,
    legal_status_is_association,
)


class BestellWizardMobileView(TemplateView):
    template_name = "bestell_wizard/bestell_wizard_mobile.html"

    def get_context_data(self, **kwargs):
        context_data = super().get_context_data(**kwargs)
        cache = {}
        self.add_body_style_context(context_data, cache)
        return context_data

    @classmethod
    def add_body_style_context(cls, context_data: dict, cache: dict):
        context_data["body_style"] = (
            f"background-color: {get_parameter_value(key=ParameterKeys.BESTELLWIZARD_BACKGROUND_COLOR, cache=cache)}"
        )

        background_image_url = get_parameter_value(
            key=ParameterKeys.BESTELLWIZARD_BACKGROUND_IMAGE, cache=cache
        )
        if background_image_url:
            context_data["body_style"] = (
                f"background-image: url({background_image_url}); background-repeat: repeat; background-position: center;"
            )

        context_data["cache"] = cache


class BestellWizardCoopSharesView(TemplateView):
    template_name = "bestell_wizard/bestell_wizard_coop_shares.html"

    def get(self, request, *args, **kwargs):
        check_permission_or_self(pk=kwargs["member_id"], request=request)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context_data = super().get_context_data(**kwargs)
        cache = {}
        BestellWizardMobileView.add_body_style_context(context_data, cache)
        context_data["member_id"] = kwargs["member_id"]
        member = get_object_or_404(Member, id=kwargs["member_id"])
        context_data["first_name"] = member.first_name
        context_data["last_name"] = member.last_name
        context_data["needs_banking_data"] = (
            MemberNeedsBankingDataChecker.does_member_need_banking_data(member)
        )
        context_data["member_url"] = member.get_absolute_url()
        return context_data


class BestellWizardAssociationMembershipView(TemplateView):
    template_name = "bestell_wizard/bestell_wizard_association_membership.html"

    def get(self, request, *args, **kwargs):
        check_permission_or_self(pk=kwargs["member_id"], request=request)
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context_data = super().get_context_data(**kwargs)
        cache = {}
        BestellWizardMobileView.add_body_style_context(context_data, cache)
        context_data["member_id"] = kwargs["member_id"]
        member = get_object_or_404(Member, id=kwargs["member_id"])
        context_data["first_name"] = member.first_name
        context_data["last_name"] = member.last_name
        context_data["needs_banking_data"] = (
            MemberNeedsBankingDataChecker.does_member_need_banking_data(member)
        )
        context_data["member_url"] = member.get_absolute_url()
        return context_data


class BestellWizardProductTypeView(TemplateView):
    template_name = "bestell_wizard/bestell_wizard_product_type.html"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cache = {}

    def get(self, request, *args, **kwargs):
        check_permission_or_self(pk=kwargs["member_id"], request=request)
        if not request.user.has_perm(
            Permission.Coop.MANAGE
        ) and not get_parameter_value(
            ParameterKeys.MEMBERS_CAN_UPDATE_THEIR_CONTRACTS, cache=self.cache
        ):
            raise PermissionDenied()
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context_data = super().get_context_data(**kwargs)
        BestellWizardMobileView.add_body_style_context(context_data, self.cache)
        context_data["member_id"] = kwargs["member_id"]
        context_data["product_type_id"] = kwargs["product_type_id"]

        member = get_object_or_404(Member, id=kwargs["member_id"])
        context_data["first_name"] = member.first_name
        context_data["last_name"] = member.last_name
        context_data["needs_banking_data"] = (
            MemberNeedsBankingDataChecker.does_member_need_banking_data(member)
        )
        context_data["member_url"] = member.get_absolute_url()
        return context_data


class BestellWizardConfirmOrderApiView(APIView):
    permission_classes = []

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: OrderConfirmationResponseSerializer},
        request=BestellWizardConfirmOrderRequestSerializer,
    )
    def post(self, request):
        serializer = BestellWizardConfirmOrderRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = {
            "order_confirmed": True,
            "error": None,
        }
        try:
            with transaction.atomic():
                member, waiting_list_entry = (
                    self.validate_everything_and_apply_all_changes(
                        validated_serializer_data=serializer.validated_data,
                        request=request,
                        cache=self.cache,
                    )
                )
                feedback = serializer.validated_data.get("feedback")
                if feedback:
                    OrderFeedback.objects.create(
                        member=member,
                        waiting_list_entry=waiting_list_entry,
                        feedback_text=feedback,
                    )
        except ValidationError as error:
            data = {
                "order_confirmed": False,
                "error": ",".join(error.messages),
            }

        return Response(OrderConfirmationResponseSerializer(data).data)

    @classmethod
    def validate_everything_and_apply_all_changes(
        cls, validated_serializer_data: dict, request, cache: dict
    ) -> tuple[Member | None, WaitingListEntry | None]:
        if not validated_serializer_data["privacy_policy_read"]:
            raise ValidationError("Die Datenschutzklärung muss akzeptiert werden.")

        BestellWizardOrderValidator.validate_pickup_locations_not_hidden(
            pickup_location_ids=validated_serializer_data["pickup_location_ids"],
            cache=cache,
        )

        order = TapirOrderBuilder.build_tapir_order_from_shopping_cart_serializer(
            validated_serializer_data["shopping_cart_order"], cache=cache
        )
        force_waiting_list = get_parameter_value(
            ParameterKeys.BESTELLWIZARD_FORCE_WAITING_LIST, cache=cache
        )
        if len(order) > 0 and force_waiting_list:
            raise ValidationError("Nur Warteliste-Einträge sind erlaubt.")

        member = None
        waiting_list_entry = None

        become_member_now = validated_serializer_data["become_member_now"]
        if force_waiting_list or (
            not legal_status_is_cooperative(cache=cache)
            and not legal_status_is_association(cache=cache)
        ):
            become_member_now = False

        if len(order) > 0 or become_member_now:
            member = cls.validate_and_fulfill_order(
                request=request,
                validated_serializer_data=validated_serializer_data,
                cache=cache,
            )

        order_waiting_list = (
            TapirOrderBuilder.build_tapir_order_from_shopping_cart_serializer(
                validated_serializer_data["shopping_cart_waiting_list"],
                cache=cache,
            )
        )

        if (
            force_waiting_list
            or len(order_waiting_list) > 0
            or len(validated_serializer_data["pickup_location_ids"]) > 1
        ):
            if member is None:
                waiting_list_entry = (
                    cls.validate_and_create_waiting_list_entry_potential_member(
                        validated_serializer_data=validated_serializer_data, cache=cache
                    )
                )
            else:
                cls.validate_and_create_waiting_list_entry_existing_member(
                    member=member,
                    validated_serializer_data=validated_serializer_data,
                    cache=cache,
                )

        return member, waiting_list_entry

    @classmethod
    def validate_and_fulfill_order(
        cls,
        request,
        validated_serializer_data: dict,
        cache: dict,
    ) -> Member:
        contract_start_date = BestellWizardOrderValidator.validated_growing_period_and_get_contract_start_date(
            validated_serializer_data["growing_period_id"], cache=cache
        )

        BestellWizardOrderValidator.validate_order_and_user_data_and_distribution_channels(
            validated_serializer_data=validated_serializer_data,
            contract_start_date=contract_start_date,
            cache=cache,
        )
        delivery_address_input = cls.build_delivery_address_input(
            validated_serializer_data=validated_serializer_data
        )
        BestellWizardOrderValidator.validate_home_delivery_address(
            pickup_location_ids=validated_serializer_data["pickup_location_ids"],
            delivery_address_input=delivery_address_input,
            personal_data=validated_serializer_data["personal_data"],
            cache=cache,
        )

        return BestellWizardOrderFulfiller.create_member_and_fulfill_order(
            validated_serializer_data=validated_serializer_data,
            delivery_address_input=delivery_address_input,
            contract_start_date=contract_start_date,
            request=request,
            cache=cache,
        )

    @classmethod
    def validate_and_create_waiting_list_entry_potential_member(
        cls, validated_serializer_data: dict, cache: dict
    ) -> WaitingListEntry:
        waiting_list_order = (
            TapirOrderBuilder.build_tapir_order_from_shopping_cart_serializer(
                shopping_cart=validated_serializer_data["shopping_cart_waiting_list"],
                cache=cache,
            )
        )
        validated_serializer_data["personal_data"]["email"] = EmailNormaliser.normalise(
            validated_serializer_data["personal_data"]["email"]
        )
        WaitingListEntryValidator.validate_creation_of_waiting_list_entry_for_a_potential_member(
            order=waiting_list_order,
            email=validated_serializer_data["personal_data"]["email"],
            number_of_coop_shares=validated_serializer_data["number_of_coop_shares"],
            cache=cache,
        )
        PersonalDataValidator.validate_phone_number_is_valid(
            phone_number=validated_serializer_data["personal_data"]["phone_number"],
            cache=cache,
        )
        delivery_address_input = cls.build_delivery_address_input(
            validated_serializer_data=validated_serializer_data
        )
        BestellWizardOrderValidator.validate_home_delivery_address(
            pickup_location_ids=validated_serializer_data["pickup_location_ids"],
            delivery_address_input=delivery_address_input,
            personal_data=validated_serializer_data["personal_data"],
            cache=cache,
        )
        entry = WaitingListEntryCreator.create_entry_potential_member(
            order=waiting_list_order,
            pickup_location_ids_in_priority_order=validated_serializer_data[
                "pickup_location_ids"
            ],
            number_of_coop_shares=validated_serializer_data["number_of_coop_shares"],
            personal_data=validated_serializer_data["personal_data"],
            delivery_address_input=delivery_address_input,
            growing_period_id=validated_serializer_data["growing_period_id"],
            cache=cache,
        )
        WaitingListEntryConfirmationEmailSender.send_confirmation_mail(
            entry=entry,
            potential_member_info=TransactionalTriggerData.RecipientOutsideOfBaseQueryset(
                email=validated_serializer_data["personal_data"]["email"],
                first_name=validated_serializer_data["personal_data"]["first_name"],
                last_name=validated_serializer_data["personal_data"]["last_name"],
            ),
        )
        return entry

    @classmethod
    def validate_and_create_waiting_list_entry_existing_member(
        cls,
        member: Member,
        validated_serializer_data: dict,
        cache: dict,
    ):
        waiting_list_order = (
            TapirOrderBuilder.build_tapir_order_from_shopping_cart_serializer(
                shopping_cart=validated_serializer_data["shopping_cart_waiting_list"],
                cache=cache,
            )
        )
        WaitingListEntryValidator.validate_creation_of_waiting_list_entry_for_an_existing_member(
            member_id=member.id, order=waiting_list_order, cache=cache
        )

        entry = WaitingListEntryCreator.create_entry_existing_member(
            order=waiting_list_order,
            pickup_location_ids_in_priority_order=validated_serializer_data[
                "pickup_location_ids"
            ],
            member=member,
            growing_period_id=validated_serializer_data["growing_period_id"],
            cache=cache,
        )
        WaitingListEntryConfirmationEmailSender.send_confirmation_mail(
            entry=entry,
            existing_member_id=member.id,
        )

    @staticmethod
    def build_delivery_address_input(
        validated_serializer_data: dict,
    ) -> DeliveryAddressInput:
        delivery_address = validated_serializer_data.get("delivery_address")
        drop_off_location = (
            "" if delivery_address is None else delivery_address["drop_off_location"]
        )
        if delivery_address is None or delivery_address["same_as_billing_address"]:
            return DeliveryAddressInput(
                same_as_billing_address=True,
                street="",
                street_2="",
                postcode="",
                city="",
                country="",
                drop_off_location=drop_off_location,
            )

        return DeliveryAddressInput(
            same_as_billing_address=False,
            street=delivery_address["street"],
            street_2=delivery_address["street_2"],
            postcode=delivery_address["postcode"],
            city=delivery_address["city"],
            country=delivery_address["country"],
            drop_off_location=drop_off_location,
        )


class BestellWizardOrderEvaluationApiView(APIView):
    permission_classes = []

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cache = {}

    @extend_schema(
        responses={200: BestellWizardOrderEvaluationResponseSerializer},
        request=BestellWizardOrderEvaluationRequestSerializer,
    )
    def post(self, request):
        serializer = BestellWizardOrderEvaluationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order = TapirOrderBuilder.build_tapir_order_from_shopping_cart_serializer(
            shopping_cart=serializer.validated_data["shopping_cart"], cache=self.cache
        )
        growing_period = get_object_or_404(
            GrowingPeriod, id=serializer.validated_data["growing_period_id"]
        )
        contract_start_date = (
            ContractStartDateCalculator.get_next_contract_start_date_in_growing_period(
                growing_period=growing_period,
                apply_buffer_time=True,
                cache=self.cache,
            )
        )

        response_data = {
            "ids_of_product_types_over_capacity": ProductsOverCapacityForOrderProvider.get_product_type_ids(
                order=order, contract_start_date=contract_start_date, cache=self.cache
            ),
            "ids_of_products_over_capacity": ProductsOverCapacityForOrderProvider.get_product_ids(
                order=order, contract_start_date=contract_start_date, cache=self.cache
            ),
            "pickup_location_ids_with_enough_capacity_for_order": PickupLocationsWithEnoughCapacityProvider.get_pickup_location_ids(
                order=order, subscription_start=contract_start_date, cache=self.cache
            ),
            "delivery_date_by_pickup_location_id_and_product_type_id": FirstDeliveryDatesProvider.get_delivery_date_by_pickup_location_id_and_product_type_id(
                order=order, contract_start_date=contract_start_date, cache=self.cache
            ),
        }
        return Response(
            BestellWizardOrderEvaluationResponseSerializer(response_data).data
        )


class BestellWizardBaseDataApiView(APIView):
    permission_classes = []

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cache = {}

    @staticmethod
    def build_logo_url(cache: dict):
        # The wizard may have a light background: themes can ship a dark logo for it
        theme = get_parameter_value(key=ParameterKeys.ORGANISATION_THEME, cache=cache)
        dark_logo = f"core/themes/{theme}/images/Logo_dark.webp"
        if staticfiles_storage.exists(dark_logo):
            return static(dark_logo)
        return static(f"core/themes/{theme}/images/Logo_white.webp")

    @extend_schema(
        responses={200: BestellWizardBaseDataResponseSerializer},
    )
    def get(self, request):
        available_growing_periods = (
            GrowingPeriodChoiceProvider.get_available_growing_periods(
                reference_date=get_today(cache=self.cache), cache=self.cache
            )
        )
        growing_period_choices = [
            GrowingPeriodChoiceBuilder.build(
                growing_period=growing_period, cache=self.cache
            )
            for growing_period in available_growing_periods
        ]

        response_data = self.build_simple_response_fields(self.cache)
        response_data["association_deposit"] = AssociationDepositPolicy.get_settings(
            self.cache
        )

        trial_period_length_in_weeks = 0
        if get_parameter_value(
            key=ParameterKeys.TRIAL_PERIOD_ENABLED, cache=self.cache
        ):
            trial_period_length_in_weeks = get_parameter_value(
                key=ParameterKeys.TRIAL_PERIOD_DURATION, cache=self.cache
            )

        response_data.update(
            {
                "association_membership_types": AssociationMembershipType.objects.order_by(
                    "order_in_bestell_wizard"
                ).filter(
                    deleted=False, hidden_in_bestell_wizard=False
                ),
                "show_coop_content": legal_status_is_cooperative(cache=self.cache),
                "trial_period_length_in_weeks": trial_period_length_in_weeks,
                "payment_rhythm_choices": {
                    rhythm: MemberPaymentRhythmService.get_rhythm_display_name(
                        rhythm=rhythm
                    )
                    for rhythm in MemberPaymentRhythmService.get_allowed_rhythms(
                        cache=self.cache
                    )
                },
                "logo_url": self.build_logo_url(cache=self.cache),
                "distribution_channels": QuestionnaireSourceService.get_questionnaire_source_choices(
                    cache=self.cache
                ),
                "solidarity_contribution_choices": SolidarityValidator.get_solidarity_dropdown_values(
                    cache=self.cache
                ),
                "growing_period_choices": growing_period_choices,
                "legal_status": get_parameter_value(
                    key=ParameterKeys.ORGANISATION_LEGAL_STATUS, cache=self.cache
                ),
                "strings": self.build_strings_object(cache=self.cache),
                "images": self.build_images_object(cache=self.cache),
                "debug": settings.DEBUG,
            }
        )

        return Response(
            BestellWizardBaseDataResponseSerializer(
                response_data,
                context={"cache": self.cache},
            ).data
        )

    @classmethod
    def build_simple_response_fields(cls, cache: dict):
        serializer_key_to_parameter_key_map = {
            "price_of_a_share": ParameterKeys.COOP_SHARE_PRICE,
            "coop_min_shares": ParameterKeys.COOP_MIN_SHARES,
            "coop_share_instalments_enabled": ParameterKeys.COOP_SHARES_INSTALMENTS_ENABLED,
            "coop_share_instalment_amount": ParameterKeys.COOP_SHARES_INSTALMENT_AMOUNT,
            "theme": ParameterKeys.ORGANISATION_THEME,
            "allow_investing_membership": ParameterKeys.COOP_SHARES_INDEPENDENT_FROM_HARVEST_SHARES,
            "force_waiting_list": ParameterKeys.BESTELLWIZARD_FORCE_WAITING_LIST,
            "intro_enabled": ParameterKeys.BESTELLWIZARD_SHOW_INTRO,
            "student_status_allowed": ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES,
            "phone_number_required": ParameterKeys.MEMBER_PHONE_NUMBER_REQUIRED,
            "label_checkbox_sepa_mandat": ParameterKeys.BESTELLWIZARD_SEPA_MANDAT_CHECKBOX_LABEL,
            "explanation_checkbox_sepa_mandat": ParameterKeys.BESTELLWIZARD_SEPA_MANDAT_CHECKBOX_TEXT,
            "label_checkbox_contract_policy": ParameterKeys.BESTELLWIZARD_CONTRACT_POLICY_CHECKBOX_LABEL,
            "explanation_checkbox_contract_policy": ParameterKeys.BESTELLWIZARD_CONTRACT_POLICY_CHECKBOX_TEXT,
            "default_payment_rhythm": ParameterKeys.PAYMENT_DEFAULT_RHYTHM,
            "coop_statute_link": ParameterKeys.COOP_STATUTE_LINK,
            "organization_name": ParameterKeys.SITE_NAME,
            "contact_mail_address": ParameterKeys.SITE_EMAIL,
            "website_url": ParameterKeys.SITE_WEBSITE_LINK,
            "solidarity_contribution_default": ParameterKeys.SOLIDARITY_DEFAULT,
            "feedback_step_enabled": ParameterKeys.BESTELLWIZARD_STEP13_ENABLED,
            "solidarity_step_position": ParameterKeys.BESTELL_WIZARD_SOLIDARITY_STEP_POSITION,
            "legal_status": ParameterKeys.ORGANISATION_LEGAL_STATUS,
            "associations_allow_investing_membership": ParameterKeys.ASSOCIATIONS_ALLOW_SUPPORTING_MEMBERSHIP,
        }
        return {
            **cls.build_dictionary_from_config_parameters(
                serializer_key_to_parameter_key_map, cache
            ),
            "pseudonym_enabled": settings.BAKERY_ENABLED,
        }

    @classmethod
    def build_strings_object(cls, cache: dict):
        string_id_to_parameter_key_map = {
            "step1a_title": ParameterKeys.BESTELLWIZARD_STEP1A_TITLE,
            "step1a_text": ParameterKeys.BESTELLWIZARD_STEP1A_TEXT,
            "step1b_title": ParameterKeys.BESTELLWIZARD_STEP1B_TITLE,
            "step1b_text": ParameterKeys.BESTELLWIZARD_STEP1B_TEXT,
            "step2_title": ParameterKeys.BESTELLWIZARD_STEP2_TITLE,
            "step2_text": ParameterKeys.BESTELLWIZARD_STEP2_TEXT,
            "step3_title": ParameterKeys.BESTELLWIZARD_STEP3_TITLE,
            "step3_text": ParameterKeys.BESTELLWIZARD_STEP3_TEXT,
            "step3_supporting_membership_name": ParameterKeys.BESTELLWIZARD_STEP3_NAME_SUPPORTING_MEMBERSHIP,
            "step3_supporting_membership_help_text": ParameterKeys.BESTELLWIZARD_STEP3_HELP_TEXT_SUPPORTING_MEMBERSHIP,
            "step3b_title": ParameterKeys.BESTELLWIZARD_STEP3B_TITLE,
            "step3b_text": ParameterKeys.BESTELLWIZARD_STEP3B_TEXT,
            "step4b_waiting_list_modal_title": ParameterKeys.BESTELL_WIZARD_STEP4B_WAITING_LIST_MODAL_HEADER,
            "step4b_waiting_list_modal_text": ParameterKeys.BESTELL_WIZARD_STEP4B_WAITING_LIST_MODAL_TEXT,
            "step4b_base_price_label": ParameterKeys.BESTELLWIZARD_STEP4B_BASE_PRICE_LABEL,
            "step4d_title": ParameterKeys.BESTELLWIZARD_STEP4D_TITLE,
            "step4d_text": ParameterKeys.BESTELLWIZARD_STEP4D_TEXT,
            "step4d_text_supporting_member": ParameterKeys.BESTELLWIZARD_STEP4D_TEXT_SUPPORTING_MEMBER,
            "step5a_title": ParameterKeys.BESTELLWIZARD_STEP5A_TITLE,
            "step5a_text": ParameterKeys.BESTELLWIZARD_STEP5A_TEXT,
            "step5b_title": ParameterKeys.BESTELLWIZARD_STEP5B_TITLE,
            "step5b_home_delivery_title": ParameterKeys.BESTELLWIZARD_STEP5B_HOME_DELIVERY_TITLE,
            "step5c_title": ParameterKeys.BESTELLWIZARD_STEP5C_TITLE,
            "step5c_text": ParameterKeys.BESTELLWIZARD_STEP5C_TEXT,
            "home_delivery_choice_text": ParameterKeys.BESTELLWIZARD_HOME_DELIVERY_CHOICE_TEXT,
            "step6a_title": ParameterKeys.BESTELLWIZARD_STEP6A_TITLE,
            "step6a_text": ParameterKeys.BESTELLWIZARD_STEP6A_TEXT,
            "step6b_title": ParameterKeys.BESTELLWIZARD_STEP6B_TITLE,
            "step6b_text": ParameterKeys.BESTELLWIZARD_STEP6B_TEXT,
            "step6b_checkbox_statute_associations": ParameterKeys.BESTELLWIZARD_STEP6B_CHECKBOX_STATUTE_ASSOCIATIONS,
            "step6c_title": ParameterKeys.BESTELLWIZARD_STEP6C_TITLE,
            "step6c_text": ParameterKeys.BESTELLWIZARD_STEP6C_TEXT,
            "step6c_checkbox_statute": ParameterKeys.BESTELLWIZARD_STEP6C_CHECKBOX_STATUTE,
            "step6c_checkbox_commitment": ParameterKeys.BESTELLWIZARD_STEP6C_CHECKBOX_COMMITMENT,
            "step8_title": ParameterKeys.BESTELLWIZARD_STEP8_TITLE,
            "step8_text": ParameterKeys.BESTELLWIZARD_STEP8_TEXT,
            "step9_title": ParameterKeys.BESTELLWIZARD_STEP9_TITLE,
            "step9_payment_rhythm_modal_text": ParameterKeys.BESTELLWIZARD_STEP9_PAYMENT_RHYTHM_MODAL_TEXT,
            "step10_title": ParameterKeys.BESTELLWIZARD_STEP10_TITLE,
            "step10_title_waiting_list": ParameterKeys.BESTELLWIZARD_STEP10_TITLE_WAITING_LIST,
            "step_10_single_product_type_hint": ParameterKeys.BESTELLWIZARD_STEP10_SINGLE_PRODUCT_TYPE_HINT,
            "step11_title": ParameterKeys.BESTELLWIZARD_STEP11_TITLE,
            "step11_privacy_policy_label": ParameterKeys.BESTELLWIZARD_PRIVACY_POLICY_LABEL,
            "step11_privacy_policy_text": ParameterKeys.BESTELLWIZARD_PRIVACY_POLICY_EXPLANATION,
            "step11_revocation_label": ParameterKeys.BESTELLWIZARD_REVOCATION_RIGHTS_LABEL,
            "step11_revocation_text": ParameterKeys.BESTELLWIZARD_REVOCATION_RIGHTS_EXPLANATION,
            "step12_title": ParameterKeys.BESTELLWIZARD_STEP12_TITLE,
            "step13_title": ParameterKeys.BESTELLWIZARD_STEP13_TITLE,
            "step13_text": ParameterKeys.BESTELLWIZARD_STEP13_TEXT,
            "step14_title": ParameterKeys.BESTELLWIZARD_STEP14_TITLE,
            "step14_text": ParameterKeys.BESTELLWIZARD_STEP14_TEXT,
            "step14b_title": ParameterKeys.BESTELLWIZARD_STEP14B_TITLE,
            "step14b_text": ParameterKeys.BESTELLWIZARD_STEP14B_TEXT,
            "step14_back_to_website_button_text": ParameterKeys.BESTELLWIZARD_STEP14_BACK_TO_WEBSITE_BUTTON_TEXT,
            "privacy_policy_url": ParameterKeys.SITE_PRIVACY_LINK,
            "label_student_checkbox": ParameterKeys.LABEL_STUDENT_CHECKBOX,
            "student_checkbox_explanation_text": ParameterKeys.STUDENT_CHECKBOX_EXPLANATION_TEXT,
            "step10_flag_student": ParameterKeys.BESTELLWIZARD_STEP10_FLAG_STUDENT,
            "step10_text_student": ParameterKeys.BESTELLWIZARD_STEP10_TEXT_STUDENT,
            "pickup_location_label": ParameterKeys.MEMBER_DASHBOARD_PICKUP_LOCATION_LABEL,
        }
        return cls.build_dictionary_from_config_parameters(
            string_id_to_parameter_key_map, cache
        )

    @classmethod
    def build_images_object(cls, cache: dict):
        image_id_to_parameter_key_map = {
            "step1_background_image": ParameterKeys.BESTELLWIZARD_STEP1_BACKGROUND_IMAGE,
            "step2_background_image": ParameterKeys.BESTELLWIZARD_STEP2_BACKGROUND_IMAGE,
            "step3_background_image": ParameterKeys.BESTELLWIZARD_STEP3_BACKGROUND_IMAGE,
            "step4d_background_image": ParameterKeys.BESTELLWIZARD_STEP4D_BACKGROUND_IMAGE,
            "step5_background_image": ParameterKeys.BESTELLWIZARD_STEP5_BACKGROUND_IMAGE,
            "step6_background_image": ParameterKeys.BESTELLWIZARD_STEP6_BACKGROUND_IMAGE,
            "step8_background_image": ParameterKeys.BESTELLWIZARD_STEP8_BACKGROUND_IMAGE,
            "step8b_delivery_area_image": ParameterKeys.BESTELLWIZARD_STEP8B_DELIVERY_AREA_IMAGE,
            "step9_background_image": ParameterKeys.BESTELLWIZARD_STEP9_BACKGROUND_IMAGE,
            "step10_background_image": ParameterKeys.BESTELLWIZARD_STEP10_BACKGROUND_IMAGE,
            "step11_background_image": ParameterKeys.BESTELLWIZARD_STEP11_BACKGROUND_IMAGE,
            "step12_background_image": ParameterKeys.BESTELLWIZARD_STEP12_BACKGROUND_IMAGE,
            "step13_background_image": ParameterKeys.BESTELLWIZARD_STEP13_BACKGROUND_IMAGE,
            "step14_background_image": ParameterKeys.BESTELLWIZARD_STEP14_BACKGROUND_IMAGE,
        }
        return cls.build_dictionary_from_config_parameters(
            image_id_to_parameter_key_map, cache
        )

    @classmethod
    def build_dictionary_from_config_parameters(
        cls, serializer_key_to_parameter_key_map: dict, cache: dict
    ):
        return {
            serializer_key: get_parameter_value(key=parameter_key, cache=cache)
            for serializer_key, parameter_key in serializer_key_to_parameter_key_map.items()
        }


class PublicBestellWizardIsEmailAddressValidApiView(APIView):
    permission_classes = []

    @extend_schema(
        responses={200: bool},
        parameters=[OpenApiParameter(name="email", type=str)],
    )
    def get(self, request):
        email = request.query_params.get("email")

        try:
            PersonalDataValidator.validate_email_address_not_in_use(
                email=email, check_waiting_list=True
            )
        except ValidationError:
            return Response(False)

        return Response(True)


class OrderFeedbackListApiView(ListAPIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopViewPermission]
    serializer_class = OrderFeedbackSerializer
    pagination_class = LimitOffsetPagination

    @extend_schema(
        parameters=[
            OpenApiParameter(name="limit", type=int, required=True),
            OpenApiParameter(
                name="source",
                type=str,
                enum=["all", "bestell_wizard", "bidding_round"],
                required=True,
            ),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        feedbacks = OrderFeedback.objects.select_related(
            "member", "waiting_list_entry"
        ).order_by("-created_at", "id")

        source = self.request.query_params.get("source")
        if source == "bestell_wizard":
            return feedbacks.filter(bidding_round__isnull=True)
        if source == "bidding_round":
            return feedbacks.filter(bidding_round__isnull=False)
        return feedbacks
