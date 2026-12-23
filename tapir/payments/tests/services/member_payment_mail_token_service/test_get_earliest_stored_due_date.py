import datetime
from decimal import Decimal

from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.wirgarten.models import MandateReference, Payment
from tapir.wirgarten.tests.factories import MandateReferenceFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestGetEarliestStoredDueDate(TapirIntegrationTest):
    def setUp(self) -> None:
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(year=2026, month=11, day=10))
        self.mandate_reference = MandateReferenceFactory.create()

    @staticmethod
    def _create_payment(
        mandate_reference: MandateReference,
        due_date: datetime.date,
        status: str = Payment.PaymentStatus.OPEN,
    ) -> Payment:
        return PaymentFactory.create(
            mandate_ref=mandate_reference,
            type=PAYMENT_TYPE_COOP_SHARES,
            amount=Decimal(50),
            due_date=due_date,
            status=status,
            transaction=None,
        )

    def _get_earliest_stored_due_date(self) -> datetime.date | None:
        return MemberPaymentMailTokenService._get_earliest_stored_due_date(
            member=self.mandate_reference.member, cache={}
        )

    def test_getEarliestStoredDueDate_noPayments_returnsNone(self):
        self.assertIsNone(self._get_earliest_stored_due_date())

    def test_getEarliestStoredDueDate_severalUpcomingPayments_returnsEarliestDueDate(
        self,
    ):
        self._create_payment(
            mandate_reference=self.mandate_reference,
            due_date=datetime.date(year=2027, month=1, day=5),
        )
        self._create_payment(
            mandate_reference=self.mandate_reference,
            due_date=datetime.date(year=2026, month=12, day=5),
        )

        self.assertEqual(
            datetime.date(year=2026, month=12, day=5),
            self._get_earliest_stored_due_date(),
        )

    def test_getEarliestStoredDueDate_irrelevantPayments_areIgnored(self):
        self._create_payment(
            mandate_reference=self.mandate_reference,
            due_date=datetime.date(year=2026, month=11, day=9),
        )
        self._create_payment(
            mandate_reference=self.mandate_reference,
            due_date=datetime.date(year=2026, month=11, day=15),
            status=Payment.PaymentStatus.PAID,
        )
        self._create_payment(
            mandate_reference=MandateReferenceFactory.create(),
            due_date=datetime.date(year=2026, month=11, day=20),
        )

        self.assertIsNone(self._get_earliest_stored_due_date())
