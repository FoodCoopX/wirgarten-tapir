import datetime

from tapir.waiting_list.services.renewal_waiting_list_service import (
    RenewalWaitingListService,
)
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductCapacityFactory,
    ProductFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestBuildOrder(TapirIntegrationTest):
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
        self.member = MemberFactory.create()

    def _create_product(self, **kwargs):
        product = ProductFactory.create(**kwargs)
        ProductCapacityFactory.create(
            period=self.next_period, product_type=product.type
        )
        return product

    def _subscribe(self, product, quantity, **kwargs):
        SubscriptionFactory.create(
            **{
                "member": self.member,
                "period": self.current_period,
                "product": product,
                "quantity": quantity,
                **kwargs,
            }
        )

    def _build_order(self):
        return RenewalWaitingListService.build_order(
            member=self.member, growing_period=self.next_period, cache={}
        )

    def test_buildOrder_default_containsAllCurrentProductsOfTheMember(self):
        product_1 = self._create_product()
        product_2 = self._create_product()
        self._subscribe(product_1, 2)
        self._subscribe(product_2, 1)
        self._subscribe(product_2, 5, member=MemberFactory.create())

        self.assertEqual({product_1: 2, product_2: 1}, self._build_order())

    def test_buildOrder_severalSubscriptionsForTheSameProduct_addsQuantities(self):
        product = self._create_product()
        self._subscribe(product, 2)
        self._subscribe(product, 1, start_date=datetime.date(year=2026, month=9, day=7))

        self.assertEqual({product: 3}, self._build_order())

    def test_buildOrder_subscriptionAlreadyEnded_ignoresIt(self):
        product = self._create_product()
        self._subscribe(product, 1, end_date=datetime.date(year=2026, month=9, day=6))

        self.assertEqual({}, self._build_order())

    def test_buildOrder_productNotOfferedInNextGrowingPeriod_ignoresIt(self):
        product_type_not_offered = ProductFactory.create()
        deleted_product = self._create_product(deleted=True)
        self._subscribe(product_type_not_offered, 1)
        self._subscribe(deleted_product, 1)

        self.assertEqual({}, self._build_order())
