import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from tapir.payments.services.member_payment_mail_token_service import (
    MemberPaymentMailTokenService,
)
from tapir.payments.services.month_payment_builder_delivery_charges import (
    MonthPaymentBuilderDeliveryCharges,
)
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.pickup_locations.services.pickup_location_delivery_charge_service import (
    PickupLocationDeliveryChargeService,
)
from tapir.wirgarten.tests.factories import MemberFactory, SubscriptionFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


@patch.object(
    PickupLocationDeliveryChargeService,
    "get_delivery_charge_at_date",
    autospec=True,
    return_value=Decimal("0"),
)
@patch.object(
    MemberPickupLocationGetter,
    "get_member_pickup_location_id_from_cache",
    autospec=True,
    return_value=None,
)
@patch.object(
    MonthPaymentBuilderDeliveryCharges,
    "get_billable_delivery_dates_in_range",
    autospec=True,
    return_value=set(),
)
class TestGetDeliveryChargesTotal(TapirUnitTest):
    RANGE_START = datetime.date(year=2027, month=1, day=1)
    RANGE_END = datetime.date(year=2027, month=1, day=31)

    def test_getDeliveryChargesTotal_noDeliveries_returnsZero(
        self, _: MagicMock, __: MagicMock, ___: MagicMock
    ):
        result = MemberPaymentMailTokenService._get_delivery_charges_total(
            member=MemberFactory.build(),
            subscriptions=[],
            range_start=self.RANGE_START,
            range_end=self.RANGE_END,
            cache={},
        )

        self.assertEqual(Decimal(0), result)

    def test_getDeliveryChargesTotal_severalDeliveries_returnsSumOfChargesAtEachDeliveryLocation(
        self,
        mock_get_billable_delivery_dates_in_range: MagicMock,
        mock_get_member_pickup_location_id_from_cache: MagicMock,
        mock_get_delivery_charge_at_date: MagicMock,
    ):
        member = MemberFactory.build()
        subscription = SubscriptionFactory.build(member=member)
        cache = {}
        first_delivery = datetime.date(year=2027, month=1, day=7)
        second_delivery = datetime.date(year=2027, month=1, day=14)
        mock_get_billable_delivery_dates_in_range.return_value = {
            first_delivery,
            second_delivery,
        }
        pickup_location_ids = {
            first_delivery: "location_1",
            second_delivery: "location_2",
        }
        mock_get_member_pickup_location_id_from_cache.side_effect = (
            lambda member_id, reference_date, cache: pickup_location_ids[reference_date]
        )
        charges = {"location_1": Decimal("1.50"), "location_2": Decimal("2.25")}
        mock_get_delivery_charge_at_date.side_effect = (
            lambda pickup_location_id, reference_date, cache: charges[
                pickup_location_id
            ]
        )

        result = MemberPaymentMailTokenService._get_delivery_charges_total(
            member=member,
            subscriptions=[subscription],
            range_start=self.RANGE_START,
            range_end=self.RANGE_END,
            cache=cache,
        )

        self.assertEqual(Decimal("3.75"), result)
        mock_get_billable_delivery_dates_in_range.assert_called_once_with(
            subscriptions=[subscription],
            range_start=self.RANGE_START,
            range_end=self.RANGE_END,
            cache=cache,
        )
