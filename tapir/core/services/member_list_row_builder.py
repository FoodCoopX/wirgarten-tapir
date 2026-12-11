from tapir.accounts.services.email_verification_service import (
    EmailVerificationService,
)
from tapir.coop.services.member_number_service import MemberNumberService
from tapir.core.services.organisation_entry_date_annotator import (
    OrganisationEntryDateAnnotator,
)
from tapir.core.types import MemberListRow
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.solidarity_contribution.services.member_solidarity_contribution_service import (
    MemberSolidarityContributionService,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import Member
from tapir.wirgarten.utils import get_today


class MemberListRowBuilder:
    @classmethod
    def build_row(
        cls, member: Member, show_coop_shares: bool, show_deposits: bool, cache: dict
    ) -> MemberListRow:
        # Expects the annotations of MemberListApiView.build_queryset and MemberListFilter
        return MemberListRow(
            id=member.id,
            member_number=MemberNumberService.format_member_number_if_displayed(
                member=member, reference_date=get_today(cache=cache), cache=cache
            ),
            first_name=member.first_name,
            last_name=member.last_name,
            email=member.email,
            email_verified=EmailVerificationService.is_user_email_verified(user=member),
            phone_number=str(member.phone_number) if member.phone_number else None,
            coop_shares_total_value=(
                member.coop_shares_total_value if show_coop_shares else None
            ),
            deposit_agreed=member.deposit_agreed if show_deposits else None,
            deposit_exported=member.deposit_exported if show_deposits else None,
            deposit_agreement_requested=(
                member.deposit_agreement_requested if show_deposits else None
            ),
            monthly_payment=member.monthly_payment,
            current_contribution=getattr(
                member,
                MemberSolidarityContributionService.ANNOTATION_CURRENT_MEMBER_CONTRIBUTION,
            ),
            future_contribution_amount=getattr(
                member,
                MemberSolidarityContributionService.ANNOTATION_FUTURE_MEMBER_CONTRIBUTION_AMOUNT,
            ),
            future_contribution_start_date=getattr(
                member,
                MemberSolidarityContributionService.ANNOTATION_FUTURE_MEMBER_CONTRIBUTION_START_DATE,
            ),
            pickup_location_name=getattr(
                member,
                MemberPickupLocationGetter.ANNOTATION_CURRENT_PICKUP_LOCATION_NAME,
            ),
            has_pickup_location_without_subscription=cls._has_pickup_location_without_subscription(
                member=member, cache=cache
            ),
            entry_date=getattr(
                member,
                OrganisationEntryDateAnnotator.ANNOTATION_ORGANISATION_ENTRY_DATE,
            ),
            exit_date=getattr(
                member, OrganisationEntryDateAnnotator.ANNOTATION_ORGANISATION_EXIT_DATE
            ),
        )

    @staticmethod
    def _has_pickup_location_without_subscription(member: Member, cache: dict) -> bool:
        if (
            getattr(
                member, MemberPickupLocationGetter.ANNOTATION_CURRENT_PICKUP_LOCATION_ID
            )
            is None
        ):
            return False
        return (
            member.id
            not in TapirCache.get_active_and_future_subscriptions_by_member_id(
                cache=cache, reference_date=get_today(cache=cache)
            )
        )
