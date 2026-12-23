from decimal import Decimal

from tapir.deliveries.models import Joker
from tapir.deliveries.services.joker_management_service import JokerManagementService
from tapir.payments.config import CREDIT_SOURCE_ADMIN
from tapir.payments.models import MemberCredit
from tapir.payments.services.credit_payout_service import CreditPayoutService
from tapir.payments.services.joker_credit_creator import JokerCreditCreator
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.utils.shortcuts import get_last_day_of_month
from tapir.wirgarten.models import Member, Subscription
from tapir.wirgarten.utils import get_today

ADMIN_CREDIT_AMOUNT = Decimal("25.00")
ADMIN_CREDIT_MEMBER_COUNT = 5


class MemberCreditGenerator:
    """The demo credits: the ones a real instance has as well.

    A finalized credit is paid out as a negative Payment (``CreditPayoutService``), so the demo
    shows the payout in the payment list and the credit note in the invoice list.
    """

    @classmethod
    def generate_member_credits(cls):
        cache = {}
        member_credits = cls.build_joker_credits(cache=cache) + cls.build_admin_credits(
            cache=cache
        )

        MemberCredit.objects.bulk_create(member_credits)
        CreditPayoutService.create_payouts(credits=member_credits, cache=cache)

    @classmethod
    def build_joker_credits(cls, cache: dict) -> list[MemberCredit]:
        today = get_today(cache=cache)

        # The production cron creates a joker credit once a joker can no longer be cancelled and
        # dates it to the month it runs in; the demo data is generated all at once, so each credit
        # is dated to the month of its own joker - otherwise every joker credit would land in the
        # current month and the period the joker was used in would stay empty.
        joker_credits = []
        for joker in Joker.objects.filter(membercredit__isnull=True):
            if JokerManagementService.can_joker_be_cancelled(
                joker=joker, reference_date=today, cache=cache
            ):
                continue
            credit = JokerCreditCreator._build_credit_for_joker(
                joker=joker,
                reference_date=today,
                cache=cache,
                due_date=get_last_day_of_month(joker.date),
            )
            joker_credits.append(credit)
        return joker_credits

    @classmethod
    def build_admin_credits(cls, cache: dict) -> list[MemberCredit]:
        """The credits the admin dialog creates (see ``MemberCreditCreateApiView``).

        Every credit is paid out in the demo data: it produces the payout in the payment list and
        the credit note in the invoice list.
        """
        today = get_today(cache=cache)

        member_credits = []
        candidates = Member.objects.filter(email__endswith="@example.com").order_by(
            "member_no"
        )
        for member in candidates:
            if len(member_credits) >= ADMIN_CREDIT_MEMBER_COUNT:
                break
            if not Subscription.objects.filter(member=member).exists():
                continue
            rhythm = MemberPaymentRhythmService.get_member_payment_rhythm(
                member=member, reference_date=today, cache=cache
            )
            due_date = MemberPaymentRhythmService.get_first_day_of_rhythm_period(
                rhythm=rhythm, reference_date=today, cache=cache
            )
            member_credits.append(
                MemberCredit(
                    member=member,
                    due_date=due_date,
                    amount=ADMIN_CREDIT_AMOUNT,
                    purpose="Verwaltungs-Gutschrift",
                    comment="Gutschrift aus der Verwaltung (Demo-Daten)",
                    source=CREDIT_SOURCE_ADMIN,
                )
            )
        return member_credits
