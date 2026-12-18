import datetime
from decimal import Decimal

from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.wirgarten.constants import WEEKLY
from tapir.wirgarten.models import Payment, Subscription
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberPickupLocationFactory,
    PaymentFactory,
    PickupLocationFactory,
    PickupLocationOpeningTimesFactory,
    ProductFactory,
    ProductPriceFactory,
    ProductTypeFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestGetNextDebitDateIntegration(TapirIntegrationTest):
    THURSDAY = 3

    @classmethod
    def setUpTestData(cls) -> None:
        ParameterDefinitions().import_definitions(bulk_create=True)
        cls.growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=1, day=1)
        )
        cls.product = ProductFactory.create(
            type=ProductTypeFactory.create(delivery_cycle=WEEKLY[0])
        )
        ProductPriceFactory.create(
            product=cls.product,
            price=60,
            valid_from=datetime.date(year=2027, month=1, day=1),
        )

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(year=2026, month=11, day=10))
        self._set_parameter(key=ParameterKeys.TRIAL_PERIOD_ENABLED, value=False)
        self._set_parameter(key=ParameterKeys.PAYMENT_DUE_DAY, value=15)
        self._set_parameter(
            key=ParameterKeys.PAYMENT_START_DATE,
            value=datetime.date(year=2026, month=1, day=1),
        )
        self.subscription = self._create_subscription()

    def _create_subscription(self) -> Subscription:
        subscription = SubscriptionFactory.create(
            product=self.product,
            quantity=1,
            period=self.growing_period,
        )
        pickup_location = PickupLocationFactory.create()
        PickupLocationOpeningTimesFactory.create(
            pickup_location=pickup_location, day_of_week=self.THURSDAY
        )
        MemberPickupLocationFactory.create(
            member=subscription.member,
            pickup_location=pickup_location,
            valid_from=datetime.date(year=2026, month=1, day=1),
        )
        return subscription

    def _create_coop_share_payment(self, due_date: datetime.date) -> Payment:
        return PaymentFactory.create(
            mandate_ref=self.subscription.mandate_ref,
            type=PAYMENT_TYPE_COOP_SHARES,
            amount=Decimal(100),
            due_date=due_date,
            status=Payment.PaymentStatus.OPEN,
            transaction=None,
        )

    def _get_next_debit_date(self) -> str:
        return MemberPaymentMailTokenService.get_next_debit_date(
            recipient=self.subscription.member, cache={}
        )

    def test_getNextDebitDate_subscriptionOnly_returnsDueDateOfFirstSubscriptionPayment(
        self,
    ):
        self.assertEqual("15.01.2027", self._get_next_debit_date())

    def test_getNextDebitDate_coopSharesDueBeforeFirstSubscriptionPayment_returnsCoopSharesDueDate(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.PAYMENT_START_DATE,
            value=datetime.date(year=2027, month=3, day=1),
        )
        self._create_coop_share_payment(
            due_date=datetime.date(year=2027, month=2, day=15)
        )

        self.assertEqual("15.02.2027", self._get_next_debit_date())
