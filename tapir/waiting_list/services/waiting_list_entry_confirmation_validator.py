import uuid

from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404

from tapir.associations.services.association_deposit_policy import (
    AssociationDepositPolicy,
)
from tapir.associations.services.association_deposit_settings import (
    association_deposits_enabled,
)
from tapir.associations.models import AssociationMembershipType
from tapir.coop.services.coop_share_instalment_order_validator import (
    CoopShareInstalmentOrderValidator,
)
from tapir.coop.services.minimum_number_of_shares_validator import (
    MinimumNumberOfSharesValidator,
)
from tapir.coop.services.personal_data_validator import PersonalDataValidator
from tapir.pickup_locations.services.home_delivery_address_validator import (
    HomeDeliveryAddressValidator,
)
from tapir.solidarity_contribution.services.solidarity_validator import (
    SolidarityValidator,
)
from tapir.subscriptions.services.tapir_order_builder import TapirOrderBuilder
from tapir.subscriptions.types import TapirOrder
from tapir.waiting_list.services.waiting_list_entry_confirmation_applier import (
    WaitingListEntryConfirmationApplier,
)
from tapir.wirgarten.models import WaitingListEntry
from tapir.wirgarten.utils import (
    legal_status_is_cooperative,
    legal_status_is_association,
)


class WaitingListEntryConfirmationValidator:
    @classmethod
    def validate_request_and_get_waiting_list_entry(
        cls, validated_data: dict, cache: dict
    ):
        waiting_list_entry = cls.get_entry_by_id_and_validate_link_key(
            entry_id=validated_data["entry_id"], link_key=validated_data["link_key"]
        )

        if waiting_list_entry.member is None:
            cls.validate_new_member_data(
                waiting_list_entry=waiting_list_entry,
                validated_data=validated_data,
                cache=cache,
            )

        has_product_wishes = waiting_list_entry.product_wishes.filter(
            quantity__gt=0
        ).exists()
        has_deposit = (
            waiting_list_entry.member_id is None
            and association_deposits_enabled(cache)
            and bool(validated_data["association_deposit_amount"])
        )
        if (has_product_wishes or has_deposit) and not validated_data["sepa_allowed"]:
            raise ValidationError("SEPA-Mandat muss erlaubt sein")
        if has_product_wishes and not validated_data["contract_accepted"]:
            raise ValidationError("Vertragsgrundsätze müssen akzeptiert sein")

        cls.validate_home_delivery_address(waiting_list_entry=waiting_list_entry)
        cls.validate_solidarity_contribution(
            waiting_list_entry=waiting_list_entry,
            validated_data=validated_data,
            cache=cache,
        )

        return waiting_list_entry

    @classmethod
    def validate_home_delivery_address(cls, waiting_list_entry: WaitingListEntry):
        pickup_location_wish = waiting_list_entry.pickup_location_wishes.order_by(
            "priority"
        ).first()
        if pickup_location_wish is None:
            return

        HomeDeliveryAddressValidator.validate(
            address_owner=waiting_list_entry,
            pickup_location=pickup_location_wish.pickup_location,
        )

    @classmethod
    def validate_new_member_data(
        cls, waiting_list_entry: WaitingListEntry, validated_data: dict, cache: dict
    ):
        PersonalDataValidator.validate_personal_data_new_member(
            email=waiting_list_entry.email,
            phone_number=str(waiting_list_entry.phone_number),
            iban=validated_data["iban"],
            account_owner=validated_data["account_owner"],
            payment_rhythm=validated_data["payment_rhythm"],
            cache=cache,
            check_waiting_list=False,
        )
        order = TapirOrderBuilder.build_tapir_order_from_waiting_list_entry(
            waiting_list_entry
        )

        if legal_status_is_cooperative(cache=cache):
            cls.validate_number_of_shares(
                order=order,
                desired_number_of_coop_shares=validated_data["number_of_coop_shares"],
                pay_in_instalments=validated_data["pay_coop_shares_in_instalments"],
                cache=cache,
            )

        if legal_status_is_association(cache=cache):
            cls.validate_association_content(
                association_membership_type_id=validated_data.get(
                    "association_membership_type_id", None
                )
            )

            AssociationDepositPolicy.validate_registration_selection(
                amount=validated_data["association_deposit_amount"],
                has_products=any(quantity > 0 for quantity in order.values()),
                cache=cache,
                payment_option=validated_data["association_deposit_payment_option"],
            )

    @classmethod
    def validate_solidarity_contribution(
        cls, waiting_list_entry: WaitingListEntry, validated_data: dict, cache: dict
    ):
        if not WaitingListEntryConfirmationApplier.should_ask_for_solidarity_contribution(
            waiting_list_entry=waiting_list_entry, cache=cache
        ):
            return

        contract_start_date = (
            WaitingListEntryConfirmationApplier.get_contract_start_date(
                waiting_list_entry=waiting_list_entry, cache=cache
            )
        )
        if not SolidarityValidator.is_the_ordered_solidarity_allowed(
            amount=validated_data["solidarity_contribution"],
            start_date=contract_start_date,
            order=TapirOrderBuilder.build_tapir_order_from_waiting_list_entry(
                waiting_list_entry
            ),
            cache=cache,
        ):
            raise ValidationError("Solidarbeitrag zu niedrig")

    @classmethod
    def validate_association_content(cls, association_membership_type_id: str | None):
        if association_membership_type_id is None:
            raise ValidationError("Keine Vereinsmitgliedschaft ausgewählt")

        membership_type = AssociationMembershipType.objects.filter(
            id=association_membership_type_id
        ).first()
        if not membership_type:
            raise ValidationError(
                f"Unbekannte Vereinsmitgliedschafttyp-ID: {association_membership_type_id}"
            )

    @classmethod
    def validate_number_of_shares(
        cls,
        order: TapirOrder,
        desired_number_of_coop_shares: int,
        pay_in_instalments: bool,
        cache: dict,
    ):
        min_number_of_shares = (
            MinimumNumberOfSharesValidator.get_minimum_number_of_shares_for_tapir_order(
                order=order, cache=cache
            )
        )
        if desired_number_of_coop_shares < min_number_of_shares:
            raise ValidationError(
                f"Diese Bestellung erfordert mindestens {min_number_of_shares} Genossenschaftsanteile"
            )
        if pay_in_instalments:
            CoopShareInstalmentOrderValidator.validate_instalments(
                number_of_coop_shares=desired_number_of_coop_shares,
                minimum_number_of_coop_shares=min_number_of_shares,
                cache=cache,
            )

    @classmethod
    def get_entry_by_id_and_validate_link_key(
        cls, entry_id: str, link_key: str
    ) -> WaitingListEntry:
        waiting_list_entry = get_object_or_404(WaitingListEntry, id=entry_id)
        try:
            link_key = uuid.UUID(link_key)
        except ValueError:
            raise Http404(f"Unknown entry (id:{entry_id}, key:{link_key})")

        if waiting_list_entry.confirmation_link_key != link_key:
            raise Http404(f"Unknown entry (id:{entry_id}, key:{link_key})")

        return waiting_list_entry
