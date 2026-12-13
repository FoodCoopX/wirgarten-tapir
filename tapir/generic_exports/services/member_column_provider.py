from __future__ import annotations

import datetime
import locale
from decimal import Decimal
from typing import TYPE_CHECKING

from django.db.models import (
    F,
    Max,
    Min,
    Sum,
)

from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.member_number_service import MemberNumberService
from tapir.deliveries.services.joker_value_service import JokerValueService
from tapir.deliveries.services.member_specific_delivery_day_calculator import (
    MemberSpecificDeliveryDayCalculator,
)
from tapir.generic_exports.services.export_segment_manager import ExportSegmentColumn
from tapir.payments.services.intended_use_pattern_expander import (
    IntendedUsePatternExpander,
)
from tapir.pickup_locations.services.member_delivery_address_getter import (
    MemberDeliveryAddressGetter,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_monday
from tapir.utils.user_utils import UserUtils
from tapir.wirgarten.models import CoopShareTransaction
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.get_next_delivery_date import get_next_delivery_date
from tapir.wirgarten.utils import format_currency

if TYPE_CHECKING:
    from tapir.wirgarten.models import (
        Member,
    )


class MemberColumnProvider:
    COLUMN_ID_MEMBER_NUMBER = "member_number"
    COLUMN_ID_LAST_NAME = "member_last_name"
    COLUMN_ID_FIRST_NAME = "member_first_name"
    COLUMN_ID_EMAIL_ADDRESS = "member_email_address"
    COLUMN_ID_PHONE_NUMBER = "member_phone_number"
    COLUMN_ID_FULL_ADDRESS = "member_full_address"
    COLUMN_ID_ADMISSION_DATE = "member_admission_date"
    COLUMN_ID_SHARE_QUANTITY = "member_share_quantity"
    COLUMN_ID_SHARE_HISTORY = "member_share_history"
    COLUMN_ID_TERMINATION_DATE = "member_termination_date"
    COLUMN_ID_SHARE_QUANTITY_CANCELLED_IN_PREVIOUS_YEAR = (
        "member_share_quantity_cancelled_in_previous_year"
    )
    COLUMN_ID_SHARE_VALUE_CANCELLED_IN_PREVIOUS_YEAR = (
        "member_share_value_cancelled_in_previous_year"
    )
    COLUMN_ID_IBAN = "member_iban"
    COLUMN_ID_ACCOUNT_OWNER = "member_account_owner"
    COLUMN_ID_DELIVERY_DATE = "member_delivery_date"
    COLUMN_ID_DELIVERY_STREET = "member_delivery_street"
    COLUMN_ID_DELIVERY_STREET_2 = "member_delivery_street_2"
    COLUMN_ID_DELIVERY_POSTCODE = "member_delivery_postcode"
    COLUMN_ID_DELIVERY_CITY = "member_delivery_city"
    COLUMN_ID_DELIVERY_DROP_OFF_LOCATION = "member_delivery_drop_off_location"

    @classmethod
    def get_member_columns(cls) -> list[ExportSegmentColumn]:
        return [
            ExportSegmentColumn(
                id=cls.COLUMN_ID_FIRST_NAME,
                display_name="Vorname",
                description="",
                get_value=cls.get_value_member_first_name,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_LAST_NAME,
                display_name="Nachname",
                description="",
                get_value=cls.get_value_member_last_name,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_MEMBER_NUMBER,
                display_name="Mitgliedsnummer",
                description="",
                get_value=cls.get_value_member_number,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_EMAIL_ADDRESS,
                display_name="Mailadresse",
                description="",
                get_value=cls.get_value_member_email_address,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_PHONE_NUMBER,
                display_name="Telefonnummer",
                description="",
                get_value=cls.get_value_member_phone_number,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_IBAN,
                display_name="IBAN",
                description="",
                get_value=cls.get_value_member_iban,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_ACCOUNT_OWNER,
                display_name="Name Kontoinhaber",
                description="",
                get_value=cls.get_value_member_account_owner,
            ),
            ExportSegmentColumn(
                id="member_joker_credit_value",
                display_name="Joker Gutschriftwert",
                description="der Gutschriftwert ermittelt sich aus = ((hinterlegter Basisbetrag für Größe des "
                "Ernteanteils (ohne Solidarbeitrag!) / Anzahl der Lieferwochen) + Lieferzuschlag der "
                "Verteilstation) * Anzahl der genutzten Joker",
                get_value=cls.get_value_member_joker_credit_value,
            ),
            ExportSegmentColumn(
                id="member_joker_credit_intended_use",
                display_name="Joker Verwendungszweck",
                description="",
                get_value=cls.get_value_member_joker_credit_intended_use,
            ),
            ExportSegmentColumn(
                id="member_joker_credit_details",
                display_name="Joker Gutschrift Details",
                description="Gutschrift [Anzahl genutzte Joker] Joker in [Vertragsjahr]",
                get_value=cls.get_value_member_joker_credit_details,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_FULL_ADDRESS,
                display_name="Anschrift",
                description="",
                get_value=cls.get_value_member_full_address,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_SHARE_QUANTITY,
                display_name="Anzahl Anteile",
                description="",
                get_value=cls.get_value_member_share_quantity,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_ADMISSION_DATE,
                display_name="Beitrittsdatum",
                description="",
                get_value=cls.get_value_member_admission_date,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_TERMINATION_DATE,
                display_name="Austrittsdatum",
                description="",
                get_value=cls.get_value_member_termination_date,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_SHARE_HISTORY,
                display_name="Anteilshistorie",
                description="",
                get_value=cls.get_value_member_share_history,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_SHARE_QUANTITY_CANCELLED_IN_PREVIOUS_YEAR,
                display_name="Anzahl gekündigte Anteile im Vorjahr",
                description="",
                get_value=cls.get_value_member_share_quantity_cancelled_in_previous_year,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_SHARE_VALUE_CANCELLED_IN_PREVIOUS_YEAR,
                display_name="Wert gekündigte Anteile im Vorjahr (€)",
                description="",
                get_value=cls.get_value_member_share_value_cancelled_in_previous_year,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_DELIVERY_DATE,
                display_name="Liefertag",
                description="Liefertag des Mitglieds in der Kalenderwoche des Exports",
                get_value=cls.get_value_member_delivery_date,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_DELIVERY_STREET,
                display_name="Lieferadresse Straße",
                description="",
                get_value=cls.get_value_member_delivery_street,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_DELIVERY_STREET_2,
                display_name="Lieferadresse Adresszusatz",
                description="",
                get_value=cls.get_value_member_delivery_street_2,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_DELIVERY_POSTCODE,
                display_name="Lieferadresse PLZ",
                description="",
                get_value=cls.get_value_member_delivery_postcode,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_DELIVERY_CITY,
                display_name="Lieferadresse Ort",
                description="",
                get_value=cls.get_value_member_delivery_city,
            ),
            ExportSegmentColumn(
                id=cls.COLUMN_ID_DELIVERY_DROP_OFF_LOCATION,
                display_name="Alternativer Ablageort",
                description="Alternativer Ablageort bei Hauslieferung",
                get_value=cls.get_value_member_delivery_drop_off_location,
            ),
        ]

    @classmethod
    def get_value_member_first_name(cls, member: Member, _, __):
        return member.first_name

    @classmethod
    def get_value_member_last_name(cls, member: Member, _, __):
        return member.last_name

    @classmethod
    def get_value_member_number(
        cls, member: Member, reference_datetime: datetime.datetime, cache
    ):
        if MemberNumberService.should_display_member_number(
            member=member, reference_date=reference_datetime.date(), cache=cache
        ):
            return (
                MemberNumberService.format_member_number(member.member_no, cache=cache)
                or ""
            )
        return ""

    @classmethod
    def get_value_member_email_address(cls, member: Member, _, __):
        return member.email

    @classmethod
    def get_value_member_phone_number(cls, member: Member, _, __):
        return member.phone_number

    @classmethod
    def get_value_member_iban(cls, member: Member, _, __):
        return member.iban

    @classmethod
    def get_value_member_account_owner(cls, member: Member, _, __):
        return member.account_owner

    @classmethod
    def get_value_member_joker_credit_value(
        cls, member: Member, reference_datetime: datetime.datetime, cache: dict
    ):
        from tapir.deliveries.models import Joker

        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=reference_datetime.date(), cache=cache
        )
        jokers = Joker.objects.filter(
            date__gte=growing_period.start_date,
            date__lte=reference_datetime,
            member=member,
        )
        credit_value = sum(
            (
                JokerValueService.get_joker_credit_value_for_single_joker(
                    member=member, joker_date=joker.date, cache=cache
                )
                for joker in jokers
            ),
            start=Decimal(0),
        )
        return locale.format_string("%.2f", credit_value)

    @classmethod
    def get_value_member_joker_credit_intended_use(
        cls, member: Member, reference_datetime: datetime.datetime, cache: dict
    ):
        return IntendedUsePatternExpander.expand_pattern_joker(
            pattern=get_parameter_value(
                key=ParameterKeys.PAYMENT_INTENDED_USE_JOKER_CREDIT, cache=cache
            ),
            member=member,
            reference_date=reference_datetime.date(),
            cache=cache,
        ).text

    @classmethod
    def get_value_member_joker_credit_details(
        cls, member: Member, reference_datetime: datetime.datetime, cache: dict
    ):
        from tapir.deliveries.models import Joker

        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=reference_datetime.date(), cache=cache
        )
        nb_jokers = Joker.objects.filter(
            date__gte=growing_period.start_date,
            date__lte=reference_datetime,
            member=member,
        ).count()
        date_from = growing_period.start_date.strftime("%d.%m.%Y")
        date_to = reference_datetime.strftime("%d.%m.%Y")
        return f"Gutschrift {nb_jokers} genutzte Joker in Vertragsjahr {date_from}-{date_to}"

    @classmethod
    def get_value_member_full_address(cls, member: Member, _, __):
        return UserUtils.build_display_address(
            member.street, member.street_2, member.postcode, member.city
        )

    @classmethod
    def get_value_member_share_quantity(
        cls, member: Member, reference_datetime: datetime.datetime, _
    ):
        return (
            member.coopsharetransaction_set.filter(
                valid_at__lte=reference_datetime
            ).aggregate(quantity=Sum(F("quantity")))["quantity"]
            or 0
        )

    @classmethod
    def get_value_member_share_history(
        cls, member: Member, reference_datetime: datetime.datetime, _
    ):
        return "\n".join(
            f"{transaction.quantity:+} am {transaction.valid_at.strftime('%d.%m.%Y')}"
            for transaction in member.coopsharetransaction_set.filter(
                valid_at__lte=reference_datetime
            ).order_by("valid_at")
        )

    @classmethod
    def get_value_member_admission_date(cls, member: Member, _, __):
        min_valid_at = member.coopsharetransaction_set.aggregate(
            min_valid_at=Min("valid_at")
        )["min_valid_at"]
        if not min_valid_at:
            return ""
        return min_valid_at.strftime("%d.%m.%Y")

    @classmethod
    def get_value_member_termination_date(cls, member: Member, _, __):
        agg = member.coopsharetransaction_set.aggregate(
            max_valid_at=Max("valid_at"),
            quantity=Sum(F("quantity")),
        )
        if agg["quantity"] or not agg["max_valid_at"]:
            return ""
        return agg["max_valid_at"].strftime("%d.%m.%Y")

    @classmethod
    def get_value_member_share_quantity_cancelled_in_previous_year(
        cls, member: Member, reference_datetime: datetime.datetime, _
    ):
        return -(
            cls._get_cancellations_in_previous_year(
                member=member, reference_datetime=reference_datetime
            ).aggregate(quantity=Sum(F("quantity")))["quantity"]
            or 0
        )

    @classmethod
    def get_value_member_share_value_cancelled_in_previous_year(
        cls, member: Member, reference_datetime: datetime.datetime, _
    ):
        return format_currency(
            -(
                cls._get_cancellations_in_previous_year(
                    member=member, reference_datetime=reference_datetime
                ).aggregate(value=Sum(F("quantity") * F("share_price")))["value"]
                or 0
            )
        )

    @staticmethod
    def _get_cancellations_in_previous_year(
        member: Member, reference_datetime: datetime.datetime
    ):
        return member.coopsharetransaction_set.filter(
            transaction_type=CoopShareTransaction.CoopShareTransactionType.CANCELLATION,
            valid_at__year=reference_datetime.year - 1,
        )

    @classmethod
    def get_value_member_delivery_date(
        cls, member: Member, reference_datetime: datetime.datetime, cache: dict
    ):
        delivery_date = get_next_delivery_date(
            reference_date=get_monday(reference_datetime.date()), cache=cache
        )
        return MemberSpecificDeliveryDayCalculator.get_specific_delivery_date(
            member_id=member.id, delivery_date=delivery_date, cache=cache
        ).strftime("%d.%m.%Y")

    @classmethod
    def get_value_member_delivery_street(cls, member: Member, _, __):
        return MemberDeliveryAddressGetter.get_delivery_address(
            address_owner=member
        ).street

    @classmethod
    def get_value_member_delivery_street_2(cls, member: Member, _, __):
        return MemberDeliveryAddressGetter.get_delivery_address(
            address_owner=member
        ).street_2

    @classmethod
    def get_value_member_delivery_postcode(cls, member: Member, _, __):
        return MemberDeliveryAddressGetter.get_delivery_address(
            address_owner=member
        ).postcode

    @classmethod
    def get_value_member_delivery_city(cls, member: Member, _, __):
        return MemberDeliveryAddressGetter.get_delivery_address(
            address_owner=member
        ).city

    @classmethod
    def get_value_member_delivery_drop_off_location(cls, member: Member, _, __):
        return member.delivery_drop_off_location
