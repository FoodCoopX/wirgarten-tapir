import datetime
from decimal import Decimal

from django.db import transaction
from keycloak import KeycloakPutError

from tapir.accounts.models import TapirUser
from tapir.accounts.services.email_verification_service import EmailVerificationService
from tapir.accounts.services.keycloak_user_delete_service import (
    KeycloakUserDeleteService,
)
from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.associations.models import AssociationMembershipType
from tapir.associations.services.association_deposit_settings import (
    association_deposits_enabled,
)
from tapir.associations.services.association_deposit_signup_handler import (
    AssociationDepositSignupHandler,
)
from tapir.bestell_wizard.services.bestell_wizard_order_fulfiller import (
    BestellWizardOrderFulfiller,
)
from tapir.coop.services.member_number_service import MemberNumberService
from tapir.core.services.member_extra_email_address_releaser import (
    MemberExtraEmailAddressReleaser,
)
from tapir.payments.services.account_identifier_normalizer import (
    AccountIdentifierNormalizer,
)
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.pickup_locations.services.member_delivery_address_setter import (
    MemberDeliveryAddressSetter,
)
from tapir.pickup_locations.services.member_pickup_location_setter import (
    MemberPickupLocationSetter,
)
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.solidarity_contribution.services.member_solidarity_contribution_service import (
    MemberSolidarityContributionService,
)
from tapir.subscriptions.services.apply_tapir_order_manager import (
    ApplyTapirOrderManager,
)
from tapir.subscriptions.services.contract_start_date_calculator import (
    ContractStartDateCalculator,
)
from tapir.subscriptions.services.growing_period_choice_provider import (
    GrowingPeriodChoiceProvider,
)
from tapir.subscriptions.services.tapir_order_builder import TapirOrderBuilder
from tapir.utils.services.tapir_cache import TapirCache
from tapir.waiting_list.models import WaitingListChangeConfirmedLogEntry
from tapir.wirgarten.models import (
    WaitingListEntry,
    Member,
    OrderFeedback,
)
from tapir.wirgarten.service.delivery import calculate_pickup_location_change_date
from tapir.wirgarten.utils import (
    get_now,
    get_today,
    legal_status_is_cooperative,
    legal_status_is_association,
)


class WaitingListEntryConfirmationApplier:
    @classmethod
    @transaction.atomic
    def apply_changes(
        cls,
        waiting_list_entry: WaitingListEntry,
        validated_data: dict,
        request,
        cache: dict,
    ):
        is_new_member = waiting_list_entry.member is None
        was_asked_for_solidarity_contribution = (
            cls.should_ask_for_solidarity_contribution(
                waiting_list_entry=waiting_list_entry, cache=cache
            )
        )

        member = waiting_list_entry.member
        actor = request.user if request.user.is_authenticated else member
        if is_new_member:
            member = cls.create_member(
                waiting_list_entry=waiting_list_entry,
                validated_data=validated_data,
                cache=cache,
                actor=actor,
            )

        WaitingListChangeConfirmedLogEntry().populate(actor=actor, user=member).save()

        if is_new_member:
            MemberPaymentRhythmService.assign_payment_rhythm_to_member(
                member=member,
                rhythm=validated_data["payment_rhythm"],
                valid_from=get_today(cache=cache),
                cache=cache,
                actor=actor,
            )

        reference_date = waiting_list_entry.desired_start_date
        if reference_date is None:
            reference_date = get_today(cache=cache)

        contract_start_date = cls.get_contract_start_date(
            waiting_list_entry=waiting_list_entry, cache=cache
        )

        cls.apply_pickup_location_changes(
            waiting_list_entry=waiting_list_entry,
            contract_start_date=contract_start_date,
            reference_date=reference_date,
            actor=actor,
            member=member,
            cache=cache,
        )

        if was_asked_for_solidarity_contribution:
            solidarity_contribution = (
                MemberSolidarityContributionService.assign_contribution_to_member(
                    member=member,
                    change_date=contract_start_date,
                    actor=actor,
                    cache=cache,
                    amount=Decimal(str(validated_data["solidarity_contribution"])),
                    admin_confirmed=None,
                )
            )
        else:
            solidarity_contribution = cls.get_existing_solidarity_contribution(
                member_id=member.id,
                contract_start_date=contract_start_date,
                cache=cache,
            )

        subscriptions_existed_before_changes, new_subscriptions = (
            cls.apply_subscription_changes(
                waiting_list_entry=waiting_list_entry,
                contract_start_date=contract_start_date,
                actor=actor,
                member=member,
                cache=cache,
            )
        )

        OrderFeedback.objects.filter(waiting_list_entry=waiting_list_entry).update(
            waiting_list_entry=None, member=member
        )

        if legal_status_is_association(cache=cache) and is_new_member:
            membership = BestellWizardOrderFulfiller.create_association_membership(
                member=member,
                association_membership_type=AssociationMembershipType.objects.get(
                    id=validated_data["association_membership_type_id"]
                ),
                actor=actor,
                cache=cache,
                subscriptions=new_subscriptions,
            )

            if association_deposits_enabled(cache):
                AssociationDepositSignupHandler.create_signup_deposit(
                    membership=membership,
                    amount=validated_data["association_deposit_amount"],
                    actor=actor,
                    cache=cache,
                    payment_option=validated_data["association_deposit_payment_option"],
                )

        waiting_list_entry.delete()

        coop_share_transaction = None
        if is_new_member and legal_status_is_cooperative(cache=cache):
            coop_share_transaction = BestellWizardOrderFulfiller.create_coop_shares(
                member=member,
                number_of_shares=validated_data["number_of_coop_shares"],
                subscriptions=new_subscriptions,
                cache=cache,
                actor=actor,
                pay_in_instalments=validated_data["pay_coop_shares_in_instalments"],
            )

        if len(new_subscriptions) > 0:
            ApplyTapirOrderManager.send_order_confirmation_mail(
                member=member,
                subscriptions_existed_before_changes=subscriptions_existed_before_changes,
                new_subscriptions=new_subscriptions,
                cache=cache,
                from_waiting_list=True,
                coop_share_transaction=coop_share_transaction,
                association_membership=None,
                solidarity_contribution=solidarity_contribution,
            )

    @classmethod
    def should_ask_for_solidarity_contribution(
        cls, waiting_list_entry: WaitingListEntry, cache: dict
    ) -> bool:
        if waiting_list_entry.member_id is None:
            return True

        today = get_today(cache=cache)
        return not any(
            contribution.end_date >= today
            for contribution in TapirCache.get_all_solidarity_contributions_for_member(
                member_id=waiting_list_entry.member_id, cache=cache
            )
        )

    @classmethod
    def get_existing_solidarity_contribution(
        cls, member_id: str, contract_start_date: datetime.date, cache: dict
    ) -> SolidarityContribution | None:
        relevant_contributions = [
            contribution
            for contribution in TapirCache.get_all_solidarity_contributions_for_member(
                member_id=member_id, cache=cache
            )
            if contribution.end_date >= contract_start_date
        ]
        return min(
            relevant_contributions,
            key=lambda contribution: contribution.start_date,
            default=None,
        )

    @classmethod
    def get_contract_start_date(
        cls, waiting_list_entry: WaitingListEntry, cache: dict
    ) -> datetime.date:
        reference_date = waiting_list_entry.desired_start_date
        if reference_date is None:
            reference_date = get_today(cache=cache)

        growing_periods = GrowingPeriodChoiceProvider.get_available_growing_periods(
            reference_date=reference_date, cache=cache
        )
        return (
            ContractStartDateCalculator.get_next_contract_start_date_in_growing_period(
                growing_period=growing_periods[0],
                apply_buffer_time=False,
                cache=cache,
            )
        )

    @classmethod
    def create_member(
        cls,
        waiting_list_entry: WaitingListEntry,
        validated_data: dict,
        actor: TapirUser,
        cache: dict,
    ):
        now = get_now(cache=cache)
        contracts_signed = dict.fromkeys(
            ["sepa_consent", "withdrawal_consent", "privacy_consent"], now
        )

        member = Member.objects.create(
            first_name=waiting_list_entry.first_name,
            last_name=waiting_list_entry.last_name,
            email=waiting_list_entry.email,
            username=waiting_list_entry.email,
            phone_number=waiting_list_entry.phone_number,
            street=waiting_list_entry.street,
            street_2=waiting_list_entry.street_2,
            postcode=waiting_list_entry.postcode,
            city=waiting_list_entry.city,
            country=waiting_list_entry.country,
            account_owner=validated_data["account_owner"],
            iban=AccountIdentifierNormalizer.normalize(validated_data["iban"]),
            pseudonym=waiting_list_entry.pseudonym,
            **contracts_signed,
        )
        MemberExtraEmailAddressReleaser.release_address(
            address=member.email, actor=actor
        )

        MemberNumberService.assign_member_number_if_eligible(
            member=member, actor=actor, cache=cache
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
    def apply_subscription_changes(
        cls,
        waiting_list_entry: WaitingListEntry,
        contract_start_date: datetime.date,
        actor: TapirUser,
        member: Member,
        cache: dict,
    ):
        order = TapirOrderBuilder.build_tapir_order_from_waiting_list_entry(
            waiting_list_entry
        )
        if len(order) == 0:
            return False, []

        return ApplyTapirOrderManager.apply_order_with_several_product_types(
            member=member,
            order=order,
            contract_start_date=contract_start_date,
            actor=actor,
            needs_admin_confirmation=False,
            cache=cache,
        )

    @classmethod
    def apply_pickup_location_changes(
        cls,
        waiting_list_entry: WaitingListEntry,
        contract_start_date: datetime.date,
        reference_date: datetime.date,
        actor: TapirUser,
        member: Member,
        cache: dict,
    ):
        pickup_location_change_valid_from = contract_start_date
        if not waiting_list_entry.product_wishes.exists():
            pickup_location_change_valid_from = calculate_pickup_location_change_date(
                reference_date=reference_date, cache=cache
            )

        pickup_location_wish = waiting_list_entry.pickup_location_wishes.order_by(
            "priority"
        ).first()
        if pickup_location_wish is None:
            return

        if pickup_location_wish.pickup_location.is_home_delivery:
            cls.copy_delivery_address(
                waiting_list_entry=waiting_list_entry, member=member, actor=actor
            )

        MemberPickupLocationSetter.link_member_to_pickup_location(
            pickup_location_wish.pickup_location_id,
            member=member,
            valid_from=pickup_location_change_valid_from,
            actor=actor,
            cache=cache,
        )

    @classmethod
    def copy_delivery_address(
        cls, waiting_list_entry: WaitingListEntry, member: Member, actor: TapirUser
    ):
        MemberDeliveryAddressSetter.copy_delivery_address(
            source=waiting_list_entry, target=member
        )
        MemberDeliveryAddressSetter.save_delivery_address(member=member, actor=actor)
