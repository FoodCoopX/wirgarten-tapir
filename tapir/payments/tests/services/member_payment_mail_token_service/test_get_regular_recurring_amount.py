import datetime
from decimal import Decimal

from tapir.mail.tests.factories import StaticSegmentRecipientFactory

from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.solidarity_contribution.tests.factories import (
    SolidarityContributionFactory,
)
from tapir.wirgarten.constants import WEEKLY
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    MemberPickupLocationFactory,
    PickupLocationFactory,
    PickupLocationOpeningTimesFactory,
    ProductFactory,
    ProductPriceFactory,
    ProductTypeFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestGetRegularRecurringAmount(TapirIntegrationTest):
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
        self._set_parameter(
            key=ParameterKeys.PAYMENT_PARTIAL_MONTH_PROPORTIONAL_START_DATE,
            value=datetime.date(year=2027, month=1, day=1),
        )
        self._set_parameter(key=ParameterKeys.TRIAL_PERIOD_ENABLED, value=False)
        self.member = MemberFactory.create()
        pickup_location = PickupLocationFactory.create()
        PickupLocationOpeningTimesFactory.create(
            pickup_location=pickup_location, day_of_week=self.THURSDAY
        )
        MemberPickupLocationFactory.create(
            member=self.member,
            pickup_location=pickup_location,
            valid_from=datetime.date(year=2026, month=1, day=1),
        )

    def _create_contracts(
        self,
        start_date: datetime.date,
        solidarity_contribution_end_date: datetime.date | None = None,
    ) -> None:
        SubscriptionFactory.create(
            member=self.member,
            product=self.product,
            quantity=1,
            period=self.growing_period,
            start_date=start_date,
            end_date=self.growing_period.end_date,
        )
        SolidarityContributionFactory.create(
            member=self.member,
            amount=Decimal(5),
            start_date=start_date,
            end_date=solidarity_contribution_end_date or self.growing_period.end_date,
        )

    def _get_regular_recurring_amount(self, rhythm: str) -> str:
        self._set_parameter(key=ParameterKeys.PAYMENT_DEFAULT_RHYTHM, value=rhythm)
        return MemberPaymentMailTokenService.get_regular_recurring_amount(
            recipient=self.member, cache={}
        )

    def test_getRegularRecurringAmount_recipientIsNotAMember_returnsZero(self):
        result = MemberPaymentMailTokenService.get_regular_recurring_amount(
            recipient=StaticSegmentRecipientFactory.build(), cache={}
        )

        self.assertEqual("0,00", result)

    def test_getRegularRecurringAmount_noContracts_returnsZero(self):
        self.assertEqual(
            "0,00",
            self._get_regular_recurring_amount(
                rhythm=MemberPaymentRhythm.Rhythm.MONTHLY
            ),
        )

    def test_getRegularRecurringAmount_monthlyContractStartingMidMonth_returnsFullMonthPrice(
        self,
    ):
        self._create_contracts(start_date=datetime.date(year=2027, month=2, day=15))

        self.assertEqual(
            "65,00",
            self._get_regular_recurring_amount(
                rhythm=MemberPaymentRhythm.Rhythm.MONTHLY
            ),
        )

    def test_getRegularRecurringAmount_quarterlyContractStartingMidQuarter_returnsFullQuarterPrice(
        self,
    ):
        self._create_contracts(start_date=datetime.date(year=2027, month=2, day=15))

        self.assertEqual(
            "195,00",
            self._get_regular_recurring_amount(
                rhythm=MemberPaymentRhythm.Rhythm.QUARTERLY
            ),
        )

    def test_getRegularRecurringAmount_contractInTrial_returnsAmountOfPeriodAfterTrial(
        self,
    ):
        self._set_parameter(key=ParameterKeys.TRIAL_PERIOD_ENABLED, value=True)
        self._create_contracts(
            start_date=datetime.date(year=2027, month=1, day=1),
            solidarity_contribution_end_date=datetime.date(year=2027, month=3, day=31),
        )

        self.assertEqual(
            "180,00",
            self._get_regular_recurring_amount(
                rhythm=MemberPaymentRhythm.Rhythm.QUARTERLY
            ),
        )
