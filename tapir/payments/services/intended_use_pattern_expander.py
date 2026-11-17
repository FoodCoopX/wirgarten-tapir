import datetime

from tapir.configuration.parameter import get_parameter_value
from tapir.coop.services.coop_membership_cancellation_manager import (
    CoopMembershipCancellationManager,
)
from tapir.coop.services.member_number_service import MemberNumberService
from tapir.deliveries.models import Joker
from tapir.deliveries.services.joker_value_service import JokerValueService
from tapir.payments.config import IntendedUseTokens
from tapir.payments.models import MemberCredit
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.payments.services.sepa_xml_base import SepaXmlGeneratorBase
from tapir.payments.types import TokenReplacers, ExpandedIntendedUse
from tapir.solidarity_contribution.services.member_solidarity_contribution_service import (
    MemberSolidarityContributionService,
)
from tapir.subscriptions.services.subscription_price_calculator import (
    SubscriptionPriceCalculator,
)
from tapir.utils.services.date_range_overlap_checker import DateRangeOverlapChecker
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import Payment, Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import format_date, format_currency
from tapir.wirgarten.templatetags.wirgarten import format_month_and_year


class IntendedUsePatternExpander:
    MAX_LENGTH = 140
    SHORTENED_CONTRACT_LIST_MARKER = "u.a."

    @classmethod
    def expand_pattern_contracts(
        cls,
        pattern: str,
        payment: Payment,
        cache: dict,
        token_value_overrides: dict[str, str] | None = None,
        contract_names_override: list[str] | None = None,
    ) -> ExpandedIntendedUse:
        if token_value_overrides is None:
            token_value_overrides = {}

        reference_date = payment.subscription_payment_range_end
        member = payment.mandate_ref.member

        subscriptions = IntendedUsePatternExpander.get_relevant_subscriptions(
            member=member, payment=payment, cache=cache
        )
        # Sorting to ensure consistent order in the tests
        subscriptions.sort(key=lambda subscription: subscription.product.name)

        monthly_price_without_solidarity = sum(
            SubscriptionPriceCalculator.get_monthly_price(
                subscription=subscription, reference_date=reference_date, cache=cache
            )
            for subscription in subscriptions
        )
        contract_names = (
            contract_names_override
            if contract_names_override is not None
            else [subscription.short_str() for subscription in subscriptions]
        )
        monthly_price_just_solidarity = (
            MemberSolidarityContributionService.get_member_contribution(
                member_id=member.id,
                reference_date=reference_date,
                cache=cache,
            )
        )

        replacements = cls._get_common_token_replacers(member=member, cache=cache) | {
            IntendedUseTokens.MONTHLY_PRICE_CONTRACTS_WITHOUT_SOLI: lambda: format_currency(
                monthly_price_without_solidarity
            ),
            IntendedUseTokens.MONTHLY_PRICE_CONTRACTS_WITH_SOLI: lambda: format_currency(
                monthly_price_without_solidarity + monthly_price_just_solidarity
            ),
            IntendedUseTokens.MONTHLY_PRICE_JUST_SOLI: lambda: format_currency(
                monthly_price_just_solidarity
            ),
            IntendedUseTokens.TOTAL_PRICE_CONTRACTS_WITHOUT_SOLI: lambda: format_currency(
                monthly_price_without_solidarity
                * cls._get_nb_months(
                    member=member, reference_date=reference_date, cache=cache
                )
            ),
            IntendedUseTokens.TOTAL_PRICE_CONTRACTS_WITH_SOLI: lambda: format_currency(
                (monthly_price_without_solidarity + monthly_price_just_solidarity)
                * cls._get_nb_months(
                    member=member, reference_date=reference_date, cache=cache
                )
            ),
            IntendedUseTokens.TOTAL_PRICE_JUST_SOLI: lambda: format_currency(
                monthly_price_just_solidarity
                * cls._get_nb_months(
                    member=member, reference_date=reference_date, cache=cache
                )
            ),
            IntendedUseTokens.PAYMENT_RHYTHM: lambda: MemberPaymentRhythmService.get_rhythm_display_name(
                rhythm=MemberPaymentRhythmService.get_member_payment_rhythm(
                    member=member,
                    reference_date=reference_date,
                    cache=cache,
                )
            ),
            IntendedUseTokens.PAYMENT_PERIOD: lambda: cls._format_payment_period(
                start=payment.subscription_payment_range_start,
                end=payment.subscription_payment_range_end,
            ),
        }

        result = ""
        for contract_list in cls._get_contract_list_variants(contract_names):
            result = cls._apply_replacements(
                pattern,
                replacements
                | {
                    IntendedUseTokens.CONTRACT_LIST: lambda contract_list=contract_list: contract_list
                },
                token_value_overrides=token_value_overrides,
            )
            if cls._get_length_in_export(result) <= cls.MAX_LENGTH:
                break

        return cls._fit_to_max_length(result)

    @staticmethod
    def _format_payment_period(start: datetime.date, end: datetime.date) -> str:
        if start.year == end.year:
            return f"{start.strftime('%d.%m.')}-{format_date(end)}"
        return f"{format_date(start)}-{format_date(end)}"

    @classmethod
    def _get_contract_list_variants(cls, contract_names: list[str]) -> list[str]:
        variants = [", ".join(contract_names)]
        for number_of_contracts in range(len(contract_names) - 1, -1, -1):
            shown_contracts = ", ".join(contract_names[:number_of_contracts])
            variants.append(
                f"{shown_contracts} {cls.SHORTENED_CONTRACT_LIST_MARKER}".strip()
            )
        return variants

    @classmethod
    def get_relevant_subscriptions(cls, member: Member, payment: Payment, cache: dict):
        return [
            subscription
            for subscription in TapirCache.get_all_subscriptions_for_member(
                member_id=member.id, cache=cache
            )
            if DateRangeOverlapChecker.do_ranges_overlap(
                range_1_start=payment.subscription_payment_range_start,
                range_1_end=payment.subscription_payment_range_end,
                range_2_start=subscription.start_date,
                range_2_end=subscription.end_date,
            )
        ]

    @classmethod
    def _get_nb_months(cls, member: Member, reference_date: datetime.date, cache: dict):
        payment_rhythm = MemberPaymentRhythmService.get_member_payment_rhythm(
            member=member,
            reference_date=reference_date,
            cache=cache,
        )
        return MemberPaymentRhythmService.get_number_of_months_paid_in_advance(
            rhythm=payment_rhythm
        )

    @classmethod
    def expand_pattern_coop_shares_bought(
        cls,
        pattern: str,
        member: Member,
        payment: Payment,
        number_of_shares: int,
        cache: dict,
        token_value_overrides: dict | None = None,
    ) -> ExpandedIntendedUse:
        if token_value_overrides is None:
            token_value_overrides = {}

        replacements = cls._get_common_token_replacers(member=member, cache=cache) | {
            IntendedUseTokens.NUMBER_OF_COOP_SHARES: lambda: str(number_of_shares),
            IntendedUseTokens.COOP_ENTRY_DATE: lambda: format_date(
                CoopMembershipCancellationManager.get_coop_entry_date(
                    member, cache=cache
                )
            ),
            IntendedUseTokens.COOP_SHARE_VALID_AT: lambda: cls._get_coop_share_validity_date(
                payment=payment
            ),
            IntendedUseTokens.PRICE_SINGLE_SHARE: lambda: format_currency(
                get_parameter_value(key=ParameterKeys.COOP_SHARE_PRICE, cache=cache)
            ),
            IntendedUseTokens.MANDATE_REFERENCE: lambda: payment.mandate_ref.ref,
            IntendedUseTokens.INSTALMENT_NUMBER: lambda: (
                ""
                if payment.instalment_number is None
                else str(payment.instalment_number)
            ),
            IntendedUseTokens.NUMBER_OF_INSTALMENTS: lambda: cls._get_number_of_instalments(
                payment=payment
            ),
        }

        return cls._fit_to_max_length(
            cls._apply_replacements(pattern, replacements, token_value_overrides)
        )

    @classmethod
    def _get_number_of_instalments(cls, payment: Payment):
        if payment.instalment_number is None or payment.coop_share_transaction is None:
            return ""
        # all() instead of count() to use the prefetched payments
        return str(len(payment.coop_share_transaction.payments.all()))

    @classmethod
    def _get_coop_share_validity_date(cls, payment: Payment):
        if payment.coop_share_transaction is None:
            return ""
        return format_date(payment.coop_share_transaction.valid_at)

    @classmethod
    def _get_common_token_replacers(cls, member: Member, cache: dict):
        member_number = member.member_no or 0
        return {
            IntendedUseTokens.SITE_NAME: lambda: get_parameter_value(
                key=ParameterKeys.SITE_NAME, cache=cache
            ),
            IntendedUseTokens.FIRST_NAME: lambda: member.first_name,
            IntendedUseTokens.LAST_NAME: lambda: member.last_name,
            IntendedUseTokens.MEMBER_NUMBER_SHORT: lambda: str(member_number),
            IntendedUseTokens.MEMBER_NUMBER_LONG: lambda: MemberNumberService.format_member_number(
                member_number=member_number, cache=cache
            )
            or "",
            IntendedUseTokens.MEMBER_NUMBER_WITHOUT_PREFIX: lambda: MemberNumberService.build_formatted_number(
                member_number=member_number,
                prefix="",
                length=get_parameter_value(
                    key=ParameterKeys.MEMBER_NUMBER_ZERO_PAD_LENGTH, cache=cache
                ),
            ),
        }

    @staticmethod
    def _get_token_with_braces(token: str):
        return f"{{{token}}}"

    @classmethod
    def _apply_replacements(
        cls,
        pattern,
        replacements: TokenReplacers,
        token_value_overrides: dict[str, str],
    ):
        pattern_lines = pattern.strip().split("\n")
        expanded_lines = []
        for pattern_line in pattern_lines:
            expanded_lines.append(
                cls._apply_replacements_for_line(
                    line=pattern_line,
                    replacements=replacements,
                    token_value_overrides=token_value_overrides,
                )
            )

        return "\n".join(expanded_lines)

    @classmethod
    def _get_length_in_export(cls, intended_use: str) -> int:
        return len(cls._sanitize_as_in_export(intended_use))

    @classmethod
    def _fit_to_max_length(cls, intended_use: str) -> ExpandedIntendedUse:
        if cls._get_length_in_export(intended_use) <= cls.MAX_LENGTH:
            return ExpandedIntendedUse(text=intended_use, truncated=False)

        return ExpandedIntendedUse(
            text=cls._sanitize_as_in_export(intended_use)[: cls.MAX_LENGTH].rstrip(),
            truncated=True,
        )

    @staticmethod
    def _sanitize_as_in_export(intended_use: str) -> str:
        return SepaXmlGeneratorBase.sanitize_text(intended_use)

    @classmethod
    def _apply_replacements_for_line(
        cls,
        line: str,
        replacements: TokenReplacers,
        token_value_overrides: dict[str, str],
    ):
        result = line
        for token, provider in replacements.items():
            token_with_braces = cls._get_token_with_braces(token)
            if token_with_braces not in result:
                continue

            if token in token_value_overrides:
                value = token_value_overrides[token]
            else:
                value = provider()

            result = result.replace(token_with_braces, value)
        return result

    @classmethod
    def expand_pattern_joker(
        cls,
        pattern: str,
        member: Member,
        reference_date: datetime.date,
        cache: dict,
        token_value_overrides: dict[str, str] | None = None,
    ) -> ExpandedIntendedUse:
        if token_value_overrides is None:
            token_value_overrides = {}

        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=reference_date, cache=cache
        )
        jokers = TapirCache.get_all_jokers_for_member(member_id=member.id, cache=cache)
        jokers = [
            joker
            for joker in jokers
            if growing_period.start_date <= joker.date <= growing_period.end_date
        ]

        replacements = cls._get_common_token_replacers(member=member, cache=cache) | {
            IntendedUseTokens.NUMBER_OF_JOKERS: lambda: str(len(jokers)),
            IntendedUseTokens.VALUES_OF_JOKERS: lambda: cls.get_joker_credit_values(
                member=member, jokers=jokers, cache=cache
            ),
            IntendedUseTokens.DATES_OF_JOKERS: lambda: " - ".join(
                [format_date(joker.date) for joker in jokers]
            ),
        }

        return cls._fit_to_max_length(
            cls._apply_replacements(
                pattern, replacements, token_value_overrides=token_value_overrides
            )
        )

    @classmethod
    def expand_pattern_credit_payout(
        cls,
        pattern: str,
        payment: Payment,
        cache: dict,
        token_value_overrides: dict[str, str] | None = None,
    ) -> ExpandedIntendedUse:
        if token_value_overrides is None:
            token_value_overrides = {}

        member = payment.mandate_ref.member
        replacements = cls._get_common_token_replacers(member=member, cache=cache) | {
            IntendedUseTokens.CREDIT_PAYOUT_MONTH: lambda: format_month_and_year(
                payment.due_date
            ),
            IntendedUseTokens.CREDIT_PAYOUT_YEAR: lambda: str(payment.due_date.year),
            IntendedUseTokens.CREDIT_PAYOUT_DESCRIPTION: lambda: ", ".join(
                purpose
                for purpose in (getattr(payment, "credit_purposes", []) or [])
                if purpose != MemberCredit.PLACEHOLDER_PURPOSE
            ),
        }

        return cls._fit_to_max_length(
            cls._apply_replacements(
                pattern, replacements, token_value_overrides=token_value_overrides
            )
        )

    @classmethod
    def get_joker_credit_values(cls, member: Member, jokers: list[Joker], cache: dict):
        values = [
            JokerValueService.get_joker_credit_value_for_single_joker(
                member=member, joker_date=joker.date, cache=cache
            )
            for joker in jokers
        ]

        if len(set(values)) == 1:
            return f"{format_currency(values[0])}€ * {len(values)}"

        return " - ".join(f"{format_currency(value)}€" for value in values)
