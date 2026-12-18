import datetime
from decimal import Decimal

from tapir.mail.tests.factories import StaticSegmentRecipientFactory

from tapir.payments.config import (
    PAYMENT_TYPE_ASSOCIATION_DEPOSIT,
    PAYMENT_TYPE_COOP_SHARES,
)
from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.payments.services.month_payment_builder_solidarity_contributions import (
    MonthPaymentBuilderSolidarityContributions,
)
from tapir.wirgarten.models import MandateReference, Payment
from tapir.wirgarten.tests.factories import MandateReferenceFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestGetOneTimeAmount(TapirIntegrationTest):
    TODAY = datetime.date(year=2026, month=11, day=10)

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(year=2026, month=11, day=10))
        self.mandate_reference = MandateReferenceFactory.create()

    @staticmethod
    def _create_payment(
        mandate_reference: MandateReference,
        payment_type: str,
        amount: str,
        due_date: datetime.date,
        status: str = Payment.PaymentStatus.OPEN,
    ) -> Payment:
        return PaymentFactory.create(
            mandate_ref=mandate_reference,
            type=payment_type,
            amount=Decimal(amount),
            due_date=due_date,
            status=status,
            transaction=None,
        )

    def _get_one_time_amount(self) -> str:
        return MemberPaymentMailTokenService.get_one_time_amount(
            recipient=self.mandate_reference.member, cache={}
        )

    def test_getOneTimeAmount_recipientIsNotAMember_returnsZero(self):
        result = MemberPaymentMailTokenService.get_one_time_amount(
            recipient=StaticSegmentRecipientFactory.build(), cache={}
        )

        self.assertEqual("0,00", result)

    def test_getOneTimeAmount_noPayments_returnsZero(self):
        self.assertEqual("0,00", self._get_one_time_amount())

    def test_getOneTimeAmount_coopShareInstalmentsAndDeposit_returnsSumOfAllUpcomingPayments(
        self,
    ):
        for due_date in [
            datetime.date(year=2026, month=12, day=5),
            datetime.date(year=2027, month=1, day=5),
        ]:
            self._create_payment(
                mandate_reference=self.mandate_reference,
                payment_type=PAYMENT_TYPE_COOP_SHARES,
                amount="50",
                due_date=due_date,
            )
        self._create_payment(
            mandate_reference=self.mandate_reference,
            payment_type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT,
            amount="200.50",
            due_date=self.TODAY,
        )

        self.assertEqual("300,50", self._get_one_time_amount())

    def test_getOneTimeAmount_irrelevantPayments_areIgnored(self):
        self._create_payment(
            mandate_reference=self.mandate_reference,
            payment_type=PAYMENT_TYPE_COOP_SHARES,
            amount="10",
            due_date=datetime.date(year=2026, month=11, day=9),
        )
        self._create_payment(
            mandate_reference=self.mandate_reference,
            payment_type=PAYMENT_TYPE_COOP_SHARES,
            amount="20",
            due_date=datetime.date(year=2026, month=12, day=5),
            status=Payment.PaymentStatus.PAID,
        )
        self._create_payment(
            mandate_reference=self.mandate_reference,
            payment_type=MonthPaymentBuilderSolidarityContributions.PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION,
            amount="40",
            due_date=datetime.date(year=2026, month=12, day=5),
        )
        self._create_payment(
            mandate_reference=MandateReferenceFactory.create(),
            payment_type=PAYMENT_TYPE_COOP_SHARES,
            amount="80",
            due_date=datetime.date(year=2026, month=12, day=5),
        )

        self.assertEqual("0,00", self._get_one_time_amount())
