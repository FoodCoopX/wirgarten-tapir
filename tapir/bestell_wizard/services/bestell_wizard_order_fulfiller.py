import datetime
from decimal import Decimal

from keycloak import KeycloakPutError
from tapir.payments.services.account_identifier_normalizer import (
    AccountIdentifierNormalizer,
)
from tapir.mail.models import MailCategory, MailCategoryMode
from tapir.mail.services.external_recipient_manager import ExternalRecipientManager

from tapir.accounts.models import TapirUser
from tapir.accounts.services.email_verification_service import EmailVerificationService
from tapir.core.services.member_extra_email_address_releaser import (
    MemberExtraEmailAddressReleaser,
)
from tapir.accounts.services.keycloak_user_delete_service import (
    KeycloakUserDeleteService,
)
from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.associations.services.association_deposit_settings import (
    association_deposits_enabled,
)
from tapir.associations.services.association_deposit_signup_handler import (
    AssociationDepositSignupHandler,
)
from tapir.associations.models import AssociationMembershipType
from tapir.associations.services.association_membership_change_handler import (
    AssociationMembershipChangeHandler,
)
from tapir.bestell_wizard.services.bestell_wizard_order_validator import (
    BestellWizardOrderValidator,
)
from tapir.bidding_round.services.non_bidder_contribution_service import (
    NonBidderContributionService,
)
from tapir.coop.services.coop_share_purchase_handler import CoopSharePurchaseHandler
from tapir.coop.services.member_number_service import MemberNumberService
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.pickup_locations.services.member_delivery_address_getter import (
    DeliveryAddressInput,
)
from tapir.pickup_locations.services.member_delivery_address_setter import (
    MemberDeliveryAddressSetter,
)
from tapir.pickup_locations.services.member_pickup_location_setter import (
    MemberPickupLocationSetter,
)
from tapir.solidarity_contribution.services.member_solidarity_contribution_service import (
    MemberSolidarityContributionService,
)
from tapir.subscriptions.services.apply_tapir_order_manager import (
    ApplyTapirOrderManager,
)
from tapir.subscriptions.services.contract_start_date_calculator import (
    ContractStartDateCalculator,
)
from tapir.subscriptions.services.order_validator import OrderValidator
from tapir.subscriptions.services.tapir_order_builder import TapirOrderBuilder
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.subscriptions.types import TapirOrder
from tapir.wirgarten.models import (
    Member,
    Subscription,
    QuestionaireTrafficSourceResponse,
    QuestionaireTrafficSourceOption,
)
from tapir.wirgarten.service.member import (
    send_product_order_confirmation,
    send_investing_membership_confirmation,
)
from tapir.wirgarten.utils import (
    get_today,
    get_now,
    legal_status_is_cooperative,
    legal_status_is_association,
)


class BestellWizardOrderFulfiller:
    @classmethod
    def create_member_and_fulfill_order(
        cls,
        validated_serializer_data: dict,
        delivery_address_input: DeliveryAddressInput,
        contract_start_date: datetime.date,
        request,
        cache: dict,
    ):
        order = TapirOrderBuilder.build_tapir_order_from_shopping_cart_serializer(
            validated_serializer_data["shopping_cart_order"], cache=cache
        )
        pickup_location = None
        if OrderValidator.does_order_need_a_pickup_location(order=order, cache=cache):
            pickup_location = BestellWizardOrderValidator.get_first_pickup_location_with_enough_capacity(
                pickup_location_ids=validated_serializer_data["pickup_location_ids"],
                contract_start_date=contract_start_date,
                member=None,
                order=order,
                cache=cache,
            )

        is_student = validated_serializer_data["student_status_enabled"]
        member = cls.create_member(
            personal_data=validated_serializer_data["personal_data"],
            delivery_address_input=delivery_address_input,
            is_student=is_student,
            cache=cache,
            request=request,
        )
        actor = request.user if request.user.is_authenticated else member
        MemberPaymentRhythmService.assign_payment_rhythm_to_member(
            member=member,
            rhythm=validated_serializer_data["payment_rhythm"],
            valid_from=get_today(cache=cache),
            cache=cache,
            actor=actor,
        )

        subscriptions = cls.create_subscriptions(
            order=order,
            member=member,
            actor=actor,
            contract_start_date=contract_start_date,
            cache=cache,
        )

        if OrderValidator.does_order_need_a_pickup_location(order=order, cache=cache):
            MemberPickupLocationSetter.link_member_to_pickup_location(
                pickup_location_id=pickup_location.id,
                member=member,
                valid_from=contract_start_date,
                actor=actor,
                cache=cache,
            )

        coop_share_transaction = None
        association_membership = None
        if legal_status_is_cooperative(cache=cache) and not is_student:
            coop_share_transaction = cls.create_coop_shares(
                number_of_shares=validated_serializer_data["number_of_coop_shares"],
                member=member,
                subscriptions=subscriptions,
                cache=cache,
                actor=actor,
                pay_in_instalments=validated_serializer_data[
                    "pay_coop_shares_in_instalments"
                ],
            )
        if legal_status_is_association(cache=cache):
            association_membership = cls.create_association_membership(
                association_membership_type=AssociationMembershipType.objects.get(
                    id=validated_serializer_data["association_membership_type_id"]
                ),
                member=member,
                subscriptions=subscriptions,
                cache=cache,
                actor=actor,
            )

        if association_membership is not None and association_deposits_enabled(cache):
            AssociationDepositSignupHandler.create_signup_deposit(
                membership=association_membership,
                amount=validated_serializer_data["association_deposit_amount"],
                payment_option=validated_serializer_data[
                    "association_deposit_payment_option"
                ],
                actor=actor,
                cache=cache,
            )

        solidarity_contribution_start_date = contract_start_date
        if len(subscriptions) == 0 and coop_share_transaction is not None:
            solidarity_contribution_start_date = coop_share_transaction.valid_at

        solidarity_contribution = cls.create_solidarity_contribution(
            member=member,
            contribution=validated_serializer_data["solidarity_contribution"],
            contract_start_date=solidarity_contribution_start_date,
            cache=cache,
            actor=actor,
        )

        # Latecomers (Nachzügler) pay at least the non-bidder floor when the season
        # round is already closed (never lowers the chosen contribution).
        floored_contribution = NonBidderContributionService.apply_latecomer_floor(
            member=member,
            contract_start_date=contract_start_date,
            actor=actor,
            cache=cache,
        )
        if floored_contribution is not None:
            solidarity_contribution = floored_contribution

        cls.create_questionnaire_responses(
            questionnaire_source_ids=validated_serializer_data["distribution_channels"],
            member_id=member.id,
        )

        if len(subscriptions) == 0:
            send_investing_membership_confirmation(
                member_id=member.id,
                coop_share_transaction=coop_share_transaction,
                association_membership=association_membership,
                solidarity_contribution=solidarity_contribution,
                cache=cache,
            )
        else:
            send_product_order_confirmation(
                member=member,
                subs=subscriptions,
                cache=cache,
                from_waiting_list=False,
                coop_share_transaction=coop_share_transaction,
                association_membership=association_membership,
                solidarity_contribution=solidarity_contribution,
                without_coop_shares=legal_status_is_cooperative(cache=cache)
                and is_student,
            )

        return member

    @classmethod
    def create_questionnaire_responses(
        cls, questionnaire_source_ids: list[str], member_id: str
    ):
        response = QuestionaireTrafficSourceResponse.objects.create(member_id=member_id)
        sources = QuestionaireTrafficSourceOption.objects.filter(
            id__in=questionnaire_source_ids
        )
        response.sources.set(sources)

    @classmethod
    def create_member(
        cls,
        personal_data,
        delivery_address_input: DeliveryAddressInput,
        is_student: bool,
        cache: dict,
        request,
    ):
        now = get_now(cache=cache)
        contracts_signed = dict.fromkeys(
            ["sepa_consent", "withdrawal_consent", "privacy_consent"], now
        )

        for mail_category in MailCategory.objects.filter(
            mode=MailCategoryMode.OPTIONAL_DEFAULT_ON
        ):
            ExternalRecipientManager.register_static_recipient_to_category(
                mail_category=mail_category,
                email=personal_data["email"],
                first_name=personal_data["first_name"],
            )

        member = Member(
            **personal_data,
            **contracts_signed,
            is_student=is_student,
            username=personal_data["email"]
        )
        member.iban = AccountIdentifierNormalizer.normalize(member.iban)
        MemberDeliveryAddressSetter.apply_delivery_address_input(
            target=member, delivery_address_input=delivery_address_input
        )
        member.save()
        actor = request.user if request.user.is_authenticated else member
        MemberExtraEmailAddressReleaser.release_address(
            address=member.email, actor=actor
        )
        MemberNumberService.assign_member_number_if_eligible(
            member, cache=cache, actor=actor
        )

        KeycloakUserManager.create_keycloak_user_if_necessary(
            user=member, initial_password=None
        )

        try:
            EmailVerificationService.send_verification_email(user=member, actor=member)
        except KeycloakPutError:
            KeycloakUserDeleteService.delete_user_if_exists(user=member)
            raise

        return member

    @classmethod
    def create_coop_shares(
        cls,
        number_of_shares: int,
        member: Member,
        subscriptions: list[Subscription],
        cache: dict,
        actor: TapirUser,
        pay_in_instalments: bool,
    ):
        earliest_trial_period_end = cls.get_earliest_trial_period_end(
            subscriptions=subscriptions, cache=cache
        )

        if earliest_trial_period_end is None:
            shares_valid_at = ContractStartDateCalculator.get_next_contract_start_date(
                reference_date=get_today(cache), apply_buffer_time=True, cache=cache
            )
        else:
            shares_valid_at = earliest_trial_period_end

        return CoopSharePurchaseHandler.buy_cooperative_shares(
            quantity=number_of_shares,
            member=member,
            shares_valid_at=shares_valid_at,
            cache=cache,
            actor=actor,
            pay_in_instalments=pay_in_instalments,
        )

    @classmethod
    def create_subscriptions(
        cls,
        order: TapirOrder,
        member: Member,
        contract_start_date: datetime.date,
        actor: TapirUser,
        cache: dict,
    ):
        _, subscriptions = (
            ApplyTapirOrderManager.apply_order_with_several_product_types(
                member=member,
                order=order,
                contract_start_date=contract_start_date,
                actor=actor,
                needs_admin_confirmation=True,
                cache=cache,
            )
        )

        return subscriptions

    @classmethod
    def create_solidarity_contribution(
        cls,
        member: Member,
        contribution: float,
        contract_start_date: datetime.date,
        cache: dict,
        actor: TapirUser,
    ):
        if contribution == 0:
            return None

        return MemberSolidarityContributionService.assign_contribution_to_member(
            member=member,
            change_date=contract_start_date,
            cache=cache,
            amount=Decimal(str(contribution)),
            admin_confirmed=None,
            actor=actor,
        )

    @classmethod
    def create_association_membership(
        cls,
        association_membership_type: AssociationMembershipType,
        member: Member,
        subscriptions: list[Subscription],
        cache: dict,
        actor: TapirUser,
    ):
        earliest_trial_period_end = cls.get_earliest_trial_period_end(
            subscriptions=subscriptions, cache=cache
        )

        if earliest_trial_period_end is None:
            shares_valid_at = ContractStartDateCalculator.get_next_contract_start_date(
                reference_date=get_today(cache), apply_buffer_time=True, cache=cache
            )
        else:
            shares_valid_at = earliest_trial_period_end + datetime.timedelta(days=1)

        return AssociationMembershipChangeHandler.start_membership(
            member=member,
            start_date=shares_valid_at,
            association_membership_type=association_membership_type,
            actor=actor,
            cache=cache,
        )

    @classmethod
    def get_earliest_trial_period_end(
        cls,
        subscriptions: list[Subscription],
        cache: dict,
    ):
        earliest_trial_period_end = datetime.date(
            year=datetime.MAXYEAR, month=12, day=31
        )
        at_least_one_trial_period_found = False
        for subscription in subscriptions:
            end_of_trial_period = TrialPeriodManager.get_last_day_of_trial_period(
                contract=subscription, cache=cache
            )
            if end_of_trial_period is not None:
                earliest_trial_period_end = min(
                    earliest_trial_period_end,
                    end_of_trial_period,
                )
                at_least_one_trial_period_found = True

        if at_least_one_trial_period_found:
            return earliest_trial_period_end

        return None
