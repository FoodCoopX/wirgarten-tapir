import datetime
from decimal import Decimal
from unittest.mock import Mock, patch, ANY, MagicMock

from tapir.deliveries.models import Joker
from tapir.deliveries.services.joker_value_service import JokerValueService
from tapir.utils.dataclasses import CalculationPart
from tapir.deliveries.services.member_specific_delivery_day_calculator import (
    MemberSpecificDeliveryDayCalculator,
)
from tapir.generic_exports.services.member_column_provider import MemberColumnProvider
from tapir.pickup_locations.tests.factories import PickupLocationDeliveryChargeFactory
from tapir.wirgarten.constants import WEEKLY
from tapir.wirgarten.models import Member, CoopShareTransaction
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    MemberPickupLocationFactory,
    PickupLocationFactory,
    SubscriptionFactory,
    CoopShareTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestMemberColumnProvider(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_getValueMemberFirstName_default_returnsFirstName(self):
        member = MemberFactory.build(first_name="Bart")

        result = MemberColumnProvider.get_value_member_first_name(member, None, {})

        self.assertEqual("Bart", result)

    def test_getValueMemberLastName_default_returnsLastName(self):
        member = MemberFactory.build(last_name="Simpson")

        result = MemberColumnProvider.get_value_member_last_name(member, None, {})

        self.assertEqual("Simpson", result)

    def test_getValueMemberNumber_default_returnsMemberNumber(self):
        member = MemberFactory.build(member_no=1234)
        self._set_parameter(
            key=ParameterKeys.MEMBER_NUMBER_ONLY_AFTER_TRIAL, value=False
        )

        result = MemberColumnProvider.get_value_member_number(member, get_now(), {})

        self.assertEqual("1234", result)

    def test_getValueMemberEmailAddress_default_returnsMemberEmailAddress(self):
        member = MemberFactory.build(email="test@mail.net")

        result = MemberColumnProvider.get_value_member_email_address(member, None, {})

        self.assertEqual("test@mail.net", result)

    def test_getValueMemberPhoneNumber_default_returnsMemberPhoneNumber(self):
        member = MemberFactory.build(phone_number="+49123456")

        result = MemberColumnProvider.get_value_member_phone_number(member, None, {})

        self.assertEqual("+49123456", result)

    def test_getValueMemberIban_default_returnsMemberIban(self):
        member = MemberFactory.build(iban="test_iban")

        result = MemberColumnProvider.get_value_member_iban(member, None, {})

        self.assertEqual("test_iban", result)

    def test_getValueMemberAccountOwner_default_returnsMemberAccountOwner(self):
        member = MemberFactory.build(account_owner="test owner")

        result = MemberColumnProvider.get_value_member_account_owner(member, None, {})

        self.assertEqual("test owner", result)

    def test_getValueMemberFullAddress_default_returnsMemberFullAddress(self):
        member = MemberFactory.build(
            street="Musterstraße 1", postcode="12345", city="Musterstadt"
        )

        result = MemberColumnProvider.get_value_member_full_address(member, None, {})

        self.assertEqual("Musterstraße 1, 12345 Musterstadt", result)

    def create_terminated_member_with_share_history(self):
        member = MemberFactory.create()
        start = datetime.datetime(2024, 1, 1)
        # admission
        CoopShareTransactionFactory.create(member=member, quantity=23, valid_at=start)
        # more shares
        CoopShareTransactionFactory.create(
            member=member, quantity=19, valid_at=start + datetime.timedelta(days=20)
        )
        # termination
        CoopShareTransactionFactory.create(
            member=member,
            quantity=-42,
            valid_at=start + datetime.timedelta(days=40),
            transaction_type=CoopShareTransaction.CoopShareTransactionType.CANCELLATION,
        )
        return member

    def test_getValueMemberShareQuantity_default_returnsMemberShareQuantity(self):
        member = self.create_terminated_member_with_share_history()

        result = MemberColumnProvider.get_value_member_share_quantity(
            member, datetime.datetime(2023, 12, 1), {}
        )
        self.assertEqual(0, result)

        result = MemberColumnProvider.get_value_member_share_quantity(
            member, datetime.datetime(2024, 1, 1), {}
        )
        self.assertEqual(23, result)

        result = MemberColumnProvider.get_value_member_share_quantity(
            member, datetime.datetime(2024, 2, 1), {}
        )
        self.assertEqual(42, result)

        result = MemberColumnProvider.get_value_member_share_quantity(
            member, datetime.datetime(2024, 3, 1), {}
        )
        self.assertEqual(0, result)

    def test_getValueMemberAdmissionDate_default_returnsMemberAdmissionDate(self):
        member = self.create_terminated_member_with_share_history()

        result = MemberColumnProvider.get_value_member_admission_date(member, None, {})
        self.assertEqual("01.01.2024", result)

    def test_getValueMemberTerminationDate_default_returnsMemberTerminationDate(self):
        member = self.create_terminated_member_with_share_history()

        result = MemberColumnProvider.get_value_member_termination_date(
            member, None, {}
        )
        self.assertEqual("10.02.2024", result)

    def test_getValueMemberShareHistory_default_returnsMemberShareHistory(self):
        member = self.create_terminated_member_with_share_history()

        result = MemberColumnProvider.get_value_member_share_history(
            member, datetime.datetime(2023, 12, 1), {}
        )
        self.assertEqual("", result)

        result = MemberColumnProvider.get_value_member_share_history(
            member, datetime.datetime(2024, 1, 1), {}
        )
        self.assertEqual("+23 am 01.01.2024", result)

        result = MemberColumnProvider.get_value_member_share_history(
            member, datetime.datetime(2024, 2, 1), {}
        )
        self.assertEqual("+23 am 01.01.2024\n+19 am 21.01.2024", result)

        result = MemberColumnProvider.get_value_member_share_history(
            member, datetime.datetime(2024, 3, 1), {}
        )
        self.assertEqual(
            "+23 am 01.01.2024\n+19 am 21.01.2024\n-42 am 10.02.2024", result
        )

    @staticmethod
    def setupJokerData(member: Member):
        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2025, month=1, day=1),
            end_date=datetime.date(year=2025, month=12, day=31),
        )
        SubscriptionFactory.create_batch(
            2,
            member=member,
            period=growing_period,
            product__type__delivery_cycle=WEEKLY[0],
        )

        joker_1 = Joker.objects.create(
            member=member, date=datetime.date(year=2025, month=1, day=2)
        )
        joker_2 = Joker.objects.create(
            member=member, date=datetime.date(year=2025, month=1, day=3)
        )
        Joker.objects.create(
            member=member, date=datetime.date(year=2025, month=1, day=4)
        )
        return [joker_1, joker_2]

    @patch.object(
        JokerValueService,
        "get_actual_delivery_date",
        autospec=True,
        side_effect=lambda joker_date, **_: joker_date,
    )
    @patch.object(JokerValueService, "_get_subscription_part", autospec=True)
    def test_getValueMemberJokerCreditValue_default_returnsSummedPriceOfAllJokersThatAreBeforeDate(
        self, mock_get_subscription_part: Mock, _: Mock
    ):
        member = MemberFactory.create()
        mock_get_subscription_part.return_value = CalculationPart(
            explanation="", value=Decimal(6)
        )
        jokers_before_date = self.setupJokerData(member)
        cache = {}

        result = MemberColumnProvider.get_value_member_joker_credit_value(
            member, datetime.datetime(year=2025, month=1, day=3), cache
        )

        # 2 subscriptions * 6 * 2 jokers
        self.assertEqual("24.00", result)

        self.assertEqual(4, mock_get_subscription_part.call_count)
        self.assertEqual(
            {joker.date for joker in jokers_before_date},
            {
                call_args.kwargs["delivery_date"]
                for call_args in mock_get_subscription_part.call_args_list
            },
        )

    @patch.object(JokerValueService, "_get_subscription_part", autospec=True)
    def test_getValueMemberJokerCreditValue_pickupLocationHasDeliveryCharge_addsChargePerJoker(
        self, mock_get_subscription_part: Mock
    ):
        member = MemberFactory.create()
        mock_get_subscription_part.return_value = CalculationPart(
            explanation="", value=Decimal(6)
        )
        self.setupJokerData(member)

        pickup_location = PickupLocationFactory.create()
        MemberPickupLocationFactory.create(
            member=member,
            pickup_location=pickup_location,
            valid_from=datetime.date(year=2025, month=1, day=1),
        )
        PickupLocationDeliveryChargeFactory.create(
            pickup_location=pickup_location,
            amount=Decimal("2.00"),
            valid_from=datetime.date(year=2025, month=1, day=1),
        )

        result = MemberColumnProvider.get_value_member_joker_credit_value(
            member, datetime.datetime(year=2025, month=1, day=3), {}
        )

        # 24 subscription value + 2.00 delivery charge per joker week
        self.assertEqual("28.00", result)

    def test_getValueMemberJokerCreditDetails_default_returnsCorrectDetails(self):
        member = MemberFactory.create()
        self.setupJokerData(member)

        result = MemberColumnProvider.get_value_member_joker_credit_details(
            member, datetime.datetime(year=2025, month=1, day=3), {}
        )

        self.assertEqual(
            "Gutschrift 2 genutzte Joker in Vertragsjahr 01.01.2025-03.01.2025", result
        )

    def test_getValueMemberShareQuantityCancelledInPreviousYear_default_returnsMemberShareQuantityCancelledInPreviousYear(
        self,
    ):
        member = self.create_terminated_member_with_share_history()

        result = MemberColumnProvider.get_value_member_share_quantity_cancelled_in_previous_year(
            member, datetime.datetime(2023, 12, 1), {}
        )
        self.assertEqual(0, result)

        result = MemberColumnProvider.get_value_member_share_quantity_cancelled_in_previous_year(
            member, datetime.datetime(2024, 12, 31), {}
        )
        self.assertEqual(0, result)

        result = MemberColumnProvider.get_value_member_share_quantity_cancelled_in_previous_year(
            member, datetime.datetime(2025, 1, 1), {}
        )
        self.assertEqual(42, result)

    def test_getValueMemberShareQuantityCancelledInPreviousYear_cancellationOnFirstOfJanuary_countsForThatYearOnly(
        self,
    ):
        member = MemberFactory.create()
        CoopShareTransactionFactory.create(
            member=member,
            quantity=-3,
            valid_at=datetime.date(2025, 1, 1),
            transaction_type=CoopShareTransaction.CoopShareTransactionType.CANCELLATION,
        )

        result = MemberColumnProvider.get_value_member_share_quantity_cancelled_in_previous_year(
            member, datetime.datetime(2025, 1, 1), {}
        )
        self.assertEqual(0, result)

        result = MemberColumnProvider.get_value_member_share_quantity_cancelled_in_previous_year(
            member, datetime.datetime(2026, 1, 1), {}
        )
        self.assertEqual(3, result)

    def test_getValueMemberShareValueCancelledInPreviousYear_default_returnsSumOfCancelledShareValues(
        self,
    ):
        member = MemberFactory.create()
        for quantity, share_price, valid_at in [
            (-2, 50, datetime.date(2025, 6, 30)),
            (-10, 100, datetime.date(2025, 12, 31)),
            (-1, 50, datetime.date(2026, 12, 31)),
        ]:
            CoopShareTransactionFactory.create(
                member=member,
                quantity=quantity,
                share_price=share_price,
                valid_at=valid_at,
                transaction_type=CoopShareTransaction.CoopShareTransactionType.CANCELLATION,
            )
        CoopShareTransactionFactory.create(
            member=member, quantity=20, valid_at=datetime.date(2025, 3, 1)
        )

        result = MemberColumnProvider.get_value_member_share_value_cancelled_in_previous_year(
            member, datetime.datetime(2026, 1, 1, 9), {}
        )

        self.assertEqual("1.100,00", result)

    def test_getValueMemberShareValueCancelledInPreviousYear_noCancellation_returnsZero(
        self,
    ):
        member = MemberFactory.create()

        result = MemberColumnProvider.get_value_member_share_value_cancelled_in_previous_year(
            member, datetime.datetime(2026, 1, 1, 9), {}
        )

        self.assertEqual("0,00", result)

    @patch.object(
        MemberSpecificDeliveryDayCalculator,
        "get_specific_delivery_date",
        autospec=True,
        return_value=datetime.date(year=2031, month=4, day=17),
    )
    def test_getValueMemberDeliveryDate_default_returnsMemberSpecificDeliveryDateInWeekOfReferenceDate(
        self, mock_get_specific_delivery_date: MagicMock
    ):
        self._set_parameter(key=ParameterKeys.DELIVERY_DAY, value=2)
        member = MemberFactory.build()

        result = MemberColumnProvider.get_value_member_delivery_date(
            member, datetime.datetime(year=2031, month=4, day=19), {}
        )

        self.assertEqual("17.04.2031", result)
        mock_get_specific_delivery_date.assert_called_once_with(
            member_id=member.id,
            delivery_date=datetime.date(year=2031, month=4, day=16),
            cache=ANY,
        )

    def test_getValueMemberDeliveryAddress_separateDeliveryAddress_returnsDeliveryAddress(
        self,
    ):
        member = MemberFactory.build(
            street="Rechnungsstraße 1",
            delivery_same_as_billing_address=False,
            delivery_street="Lieferstraße 2",
            delivery_street_2="Hinterhaus",
            delivery_postcode="54321",
            delivery_city="Lieferstadt",
            delivery_drop_off_location="Garage",
        )

        self.assertEqual(
            "Lieferstraße 2",
            MemberColumnProvider.get_value_member_delivery_street(member, None, {}),
        )
        self.assertEqual(
            "Hinterhaus",
            MemberColumnProvider.get_value_member_delivery_street_2(member, None, {}),
        )
        self.assertEqual(
            "54321",
            MemberColumnProvider.get_value_member_delivery_postcode(member, None, {}),
        )
        self.assertEqual(
            "Lieferstadt",
            MemberColumnProvider.get_value_member_delivery_city(member, None, {}),
        )
        self.assertEqual(
            "Garage",
            MemberColumnProvider.get_value_member_delivery_drop_off_location(
                member, None, {}
            ),
        )

    def test_getValueMemberDeliveryAddress_sameAsBillingAddress_returnsBillingAddress(
        self,
    ):
        member = MemberFactory.build(
            street="Rechnungsstraße 1",
            street_2="",
            postcode="12345",
            city="Rechnungsstadt",
            delivery_same_as_billing_address=True,
            delivery_street="Lieferstraße 2",
        )

        self.assertEqual(
            "Rechnungsstraße 1",
            MemberColumnProvider.get_value_member_delivery_street(member, None, {}),
        )
        self.assertEqual(
            "",
            MemberColumnProvider.get_value_member_delivery_street_2(member, None, {}),
        )
        self.assertEqual(
            "12345",
            MemberColumnProvider.get_value_member_delivery_postcode(member, None, {}),
        )
        self.assertEqual(
            "Rechnungsstadt",
            MemberColumnProvider.get_value_member_delivery_city(member, None, {}),
        )
