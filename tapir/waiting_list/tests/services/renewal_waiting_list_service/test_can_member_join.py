import datetime

from tapir.waiting_list.services.renewal_waiting_list_service import (
    RenewalWaitingListService,
)
from tapir.waiting_list.tests.factories import WaitingListEntryFactory
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductCapacityFactory,
    ProductPriceFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestCanMemberJoin(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, datetime.datetime(year=2026, month=12, day=22))
        self.current_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=3, day=2),
            end_date=datetime.date(year=2027, month=2, day=28),
        )
        self.next_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=3, day=1),
            end_date=datetime.date(year=2028, month=2, day=27),
        )
        self.product = self._create_product(must_be_subscribed_to=True)
        self.capacity = ProductCapacityFactory.create(
            period=self.next_period, product_type=self.product.type, capacity=0
        )
        self.member = MemberFactory.create()

    def _create_product(self, must_be_subscribed_to: bool):
        return ProductPriceFactory.create(
            product__type__must_be_subscribed_to=must_be_subscribed_to,
            size=1,
            valid_from=self.current_period.start_date,
        ).product

    def _subscribe(self, product, period):
        SubscriptionFactory.create(member=self.member, period=period, product=product)

    def _can_member_join(self):
        return RenewalWaitingListService.can_member_join(
            member=self.member, growing_period=self.next_period, cache={}
        )

    def test_canMemberJoin_nextGrowingPeriodFull_returnsTrue(self):
        self._subscribe(self.product, self.current_period)

        self.assertTrue(self._can_member_join())

    def test_canMemberJoin_freeCapacityInNextGrowingPeriod_returnsFalse(self):
        self._subscribe(self.product, self.current_period)
        self.capacity.capacity = 10
        self.capacity.save()

        self.assertFalse(self._can_member_join())

    def test_canMemberJoin_subscriptionsAlreadyRenewed_returnsFalse(self):
        self._subscribe(self.product, self.current_period)
        self._subscribe(self.product, self.next_period)

        self.assertFalse(self._can_member_join())

    def test_canMemberJoin_alreadyOnWaitingList_returnsFalse(self):
        self._subscribe(self.product, self.current_period)
        WaitingListEntryFactory.create(member=self.member)

        self.assertFalse(self._can_member_join())

    def test_canMemberJoin_growingPeriodNotAvailableInBestellWizard_returnsFalse(self):
        self._subscribe(self.product, self.current_period)
        self.next_period.is_available_in_bestell_wizard = False
        self.next_period.save()

        self.assertFalse(self._can_member_join())

    def test_canMemberJoin_noSubscriptionForTheRequiredProductType_returnsFalse(self):
        additional_product = self._create_product(must_be_subscribed_to=False)
        ProductCapacityFactory.create(
            period=self.next_period, product_type=additional_product.type
        )
        self._subscribe(additional_product, self.current_period)

        self.assertFalse(self._can_member_join())

    def test_canMemberJoin_noRequiredProductType_returnsFalse(self):
        self._subscribe(self.product, self.current_period)
        self.product.type.must_be_subscribed_to = False
        self.product.type.save()

        self.assertFalse(self._can_member_join())
