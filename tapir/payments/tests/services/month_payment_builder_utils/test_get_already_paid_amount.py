import datetime
from decimal import Decimal
from unittest.mock import patch, Mock

from django.utils import timezone

from tapir.payments.services.month_payment_builder_utils import MonthPaymentBuilderUtils
from tapir.payments.tests.factories import MemberCreditFactory
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.tests.factories import PaymentFactory, MandateReferenceFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestGetAlreadyPaidAmount(TapirUnitTest):
    def setUp(self):
        super().setUp()
        patcher = patch.object(TapirCache, "get_member_credits", return_value=[])
        patcher.start()
        self.addCleanup(patcher.stop)

    @patch.object(TapirCache, "get_payments_by_mandate_ref_and_type", autospec=True)
    def test_getAlreadyPaidAmount_default_considersOnlyPaymentsThatOverlapWithTheGivenRange(
        self,
        mock_get_payments_by_mandate_ref_and_type: Mock,
    ):
        range_start = datetime.date(year=2028, month=1, day=1)
        range_end = datetime.date(year=2028, month=1, day=31)
        mandate_ref = MandateReferenceFactory.build(ref="test_ref")
        product_type_name = "product_type_test_name"
        payment_1 = PaymentFactory.build(
            mandate_ref=mandate_ref,
            subscription_payment_range_start=range_start,
            subscription_payment_range_end=range_end,
            amount=3,
            type=product_type_name,
        )
        payment_2 = PaymentFactory.build(
            mandate_ref=mandate_ref,
            subscription_payment_range_start=datetime.date(year=2027, month=12, day=15),
            subscription_payment_range_end=datetime.date(year=2028, month=1, day=19),
            amount=5,
            type=product_type_name,
        )
        payment_3 = PaymentFactory.build(
            mandate_ref=mandate_ref,
            subscription_payment_range_start=datetime.date(year=2028, month=2, day=1),
            subscription_payment_range_end=datetime.date(year=2028, month=2, day=19),
            amount=7,
            type=product_type_name,
        )
        mock_get_payments_by_mandate_ref_and_type.return_value = {
            payment_1,
            payment_2,
            payment_3,
        }

        cache = Mock()
        result = MonthPaymentBuilderUtils.get_already_paid_amount(
            range_start=range_start,
            range_end=range_end,
            mandate_ref=mandate_ref,
            payment_type=product_type_name,
            generated_payments=set(),
            cache=cache,
        )

        self.assertEqual(3 + 5, result)
        mock_get_payments_by_mandate_ref_and_type.assert_called_once_with(
            mandate_ref=mandate_ref, payment_type=product_type_name, cache=cache
        )

    @patch.object(TapirCache, "get_payments_by_mandate_ref_and_type", autospec=True)
    def test_getAlreadyPaidAmount_noRelevantPayment_returns0(
        self,
        mock_get_payments_by_mandate_ref_and_type: Mock,
    ):
        range_start = datetime.date(year=2028, month=1, day=1)
        range_end = datetime.date(year=2028, month=1, day=31)
        mandate_ref = MandateReferenceFactory.build(ref="test_ref")
        product_type_name = "product_type_test_name"
        payment = PaymentFactory.build(
            mandate_ref=mandate_ref,
            subscription_payment_range_start=datetime.date(year=2028, month=2, day=1),
            subscription_payment_range_end=datetime.date(year=2028, month=2, day=19),
            amount=7,
            type=product_type_name,
        )
        mock_get_payments_by_mandate_ref_and_type.return_value = {payment}
        cache = Mock()

        result = MonthPaymentBuilderUtils.get_already_paid_amount(
            range_start=range_start,
            range_end=range_end,
            mandate_ref=mandate_ref,
            payment_type=product_type_name,
            generated_payments=set(),
            cache=cache,
        )

        self.assertEqual(0, result)
        mock_get_payments_by_mandate_ref_and_type.assert_called_once_with(
            mandate_ref=mandate_ref, payment_type=product_type_name, cache=cache
        )

    @patch.object(TapirCache, "get_payments_by_mandate_ref_and_type", autospec=True)
    def test_getAlreadyPaidAmount_generatedPaymentHasOtherMandateRef_generatedPaymentNotCounted(
        self,
        mock_get_payments_by_mandate_ref_and_type: Mock,
    ):
        range_start = datetime.date(year=2028, month=1, day=1)
        range_end = datetime.date(year=2028, month=1, day=31)
        mandate_ref_1 = MandateReferenceFactory.build(ref="test_ref1")
        mandate_ref_2 = MandateReferenceFactory.build(ref="test_ref2")
        product_type_name = "product_type_test_name"
        payment = PaymentFactory.build(
            mandate_ref=mandate_ref_2,
            subscription_payment_range_start=datetime.date(year=2028, month=1, day=1),
            subscription_payment_range_end=datetime.date(year=2028, month=2, day=19),
            amount=7,
            type=product_type_name,
        )
        mock_get_payments_by_mandate_ref_and_type.return_value = set()
        cache = Mock()

        result = MonthPaymentBuilderUtils.get_already_paid_amount(
            range_start=range_start,
            range_end=range_end,
            mandate_ref=mandate_ref_1,
            payment_type=product_type_name,
            generated_payments={payment},
            cache=cache,
        )

        self.assertEqual(0, result)
        mock_get_payments_by_mandate_ref_and_type.assert_called_once_with(
            mandate_ref=mandate_ref_1, payment_type=product_type_name, cache=cache
        )

    @patch.object(TapirCache, "get_payments_by_mandate_ref_and_type", autospec=True)
    def test_getAlreadyPaidAmount_generatedPaymentHasOtherType_generatedPaymentNotCounted(
        self,
        mock_get_payments_by_mandate_ref_and_type: Mock,
    ):
        range_start = datetime.date(year=2028, month=1, day=1)
        range_end = datetime.date(year=2028, month=1, day=31)
        mandate_ref = MandateReferenceFactory.build(ref="test_ref")
        product_type_name = "product_type_test_name"
        payment = PaymentFactory.build(
            mandate_ref=mandate_ref,
            subscription_payment_range_start=datetime.date(year=2028, month=1, day=1),
            subscription_payment_range_end=datetime.date(year=2028, month=2, day=19),
            amount=7,
            type="other_type_name",
        )
        mock_get_payments_by_mandate_ref_and_type.return_value = set()
        cache = Mock()

        result = MonthPaymentBuilderUtils.get_already_paid_amount(
            range_start=range_start,
            range_end=range_end,
            mandate_ref=mandate_ref,
            payment_type=product_type_name,
            generated_payments={payment},
            cache=cache,
        )

        self.assertEqual(0, result)
        mock_get_payments_by_mandate_ref_and_type.assert_called_once_with(
            mandate_ref=mandate_ref, payment_type=product_type_name, cache=cache
        )

    @patch.object(TapirCache, "get_payments_by_mandate_ref_and_type", autospec=True)
    def test_getAlreadyPaidAmount_generatedPaymentDoesNotOverlapWithRange_generatedPaymentNotCounted(
        self,
        mock_get_payments_by_mandate_ref_and_type: Mock,
    ):
        range_start = datetime.date(year=2028, month=1, day=1)
        range_end = datetime.date(year=2028, month=1, day=31)
        mandate_ref = MandateReferenceFactory.build(ref="test_ref")
        product_type_name = "product_type_test_name"
        payment = PaymentFactory.build(
            mandate_ref=mandate_ref,
            subscription_payment_range_start=datetime.date(year=2028, month=2, day=1),
            subscription_payment_range_end=datetime.date(year=2028, month=2, day=19),
            amount=7,
            type=product_type_name,
        )
        mock_get_payments_by_mandate_ref_and_type.return_value = set()
        cache = Mock()

        result = MonthPaymentBuilderUtils.get_already_paid_amount(
            range_start=range_start,
            range_end=range_end,
            mandate_ref=mandate_ref,
            payment_type=product_type_name,
            generated_payments={payment},
            cache=cache,
        )

        self.assertEqual(0, result)
        mock_get_payments_by_mandate_ref_and_type.assert_called_once_with(
            mandate_ref=mandate_ref, payment_type=product_type_name, cache=cache
        )

    @patch.object(TapirCache, "get_payments_by_mandate_ref_and_type", autospec=True)
    def test_getAlreadyPaidAmount_generatedPaymentIsRelevant_generatedPaymentCounted(
        self,
        mock_get_payments_by_mandate_ref_and_type: Mock,
    ):
        range_start = datetime.date(year=2028, month=1, day=1)
        range_end = datetime.date(year=2028, month=1, day=31)
        mandate_ref = MandateReferenceFactory.build(ref="test_ref")
        product_type_name = "product_type_test_name"
        payment = PaymentFactory.build(
            mandate_ref=mandate_ref,
            subscription_payment_range_start=datetime.date(year=2028, month=1, day=1),
            subscription_payment_range_end=datetime.date(year=2028, month=2, day=19),
            amount=7,
            type=product_type_name,
        )
        mock_get_payments_by_mandate_ref_and_type.return_value = set()
        cache = Mock()

        result = MonthPaymentBuilderUtils.get_already_paid_amount(
            range_start=range_start,
            range_end=range_end,
            mandate_ref=mandate_ref,
            payment_type=product_type_name,
            generated_payments={payment},
            cache=cache,
        )

        self.assertEqual(7, result)
        mock_get_payments_by_mandate_ref_and_type.assert_called_once_with(
            mandate_ref=mandate_ref, payment_type=product_type_name, cache=cache
        )

    @patch.object(TapirCache, "get_member_credits")
    @patch.object(TapirCache, "get_payments_by_mandate_ref_and_type")
    def test_getAlreadyPaidAmount_memberHasSettledCreditOfTheType_creditIsSubtracted(
        self,
        mock_get_payments_by_mandate_ref_and_type: Mock,
        mock_get_member_credits: Mock,
    ):
        range_start = datetime.date(year=2028, month=1, day=1)
        range_end = datetime.date(year=2028, month=1, day=31)
        mandate_ref = MandateReferenceFactory.build(ref="test_ref")
        product_type_name = "product_type_test_name"
        mock_get_payments_by_mandate_ref_and_type.return_value = set()
        mock_get_member_credits.return_value = [
            MemberCreditFactory.build(
                source=product_type_name,
                due_date=datetime.date(year=2028, month=1, day=15),
                amount=Decimal("15.77"),
                settled_on=timezone.now(),
            )
        ]
        cache = Mock()

        result = MonthPaymentBuilderUtils.get_already_paid_amount(
            range_start=range_start,
            range_end=range_end,
            mandate_ref=mandate_ref,
            payment_type=product_type_name,
            generated_payments=set(),
            cache=cache,
        )

        self.assertEqual(Decimal("-15.77"), result)
        mock_get_member_credits.assert_called_once_with(
            cache=cache, member_id=mandate_ref.member_id
        )

    @patch.object(TapirCache, "get_member_credits")
    @patch.object(TapirCache, "get_payments_by_mandate_ref_and_type")
    def test_getAlreadyPaidAmount_memberHasUnsettledCredit_creditNotSubtracted(
        self,
        mock_get_payments_by_mandate_ref_and_type: Mock,
        mock_get_member_credits: Mock,
    ):
        range_start = datetime.date(year=2028, month=1, day=1)
        range_end = datetime.date(year=2028, month=1, day=31)
        mandate_ref = MandateReferenceFactory.build(ref="test_ref")
        product_type_name = "product_type_test_name"
        mock_get_payments_by_mandate_ref_and_type.return_value = set()
        mock_get_member_credits.return_value = [
            MemberCreditFactory.build(
                source=product_type_name,
                due_date=datetime.date(year=2028, month=1, day=15),
                amount=Decimal("15.77"),
            )
        ]
        cache = Mock()

        result = MonthPaymentBuilderUtils.get_already_paid_amount(
            range_start=range_start,
            range_end=range_end,
            mandate_ref=mandate_ref,
            payment_type=product_type_name,
            generated_payments=set(),
            cache=cache,
        )

        self.assertEqual(Decimal("0"), result)

    @patch.object(TapirCache, "get_member_credits")
    @patch.object(TapirCache, "get_payments_by_mandate_ref_and_type")
    def test_getAlreadyPaidAmount_memberHasCreditOfAnotherType_creditNotSubtracted(
        self,
        mock_get_payments_by_mandate_ref_and_type: Mock,
        mock_get_member_credits: Mock,
    ):
        range_start = datetime.date(year=2028, month=1, day=1)
        range_end = datetime.date(year=2028, month=1, day=31)
        mandate_ref = MandateReferenceFactory.build(ref="test_ref")
        product_type_name = "product_type_test_name"
        mock_get_payments_by_mandate_ref_and_type.return_value = set()
        mock_get_member_credits.return_value = [
            MemberCreditFactory.build(
                source="other_type_name",
                due_date=datetime.date(year=2028, month=1, day=15),
                amount=Decimal("15.77"),
                settled_on=timezone.now(),
            )
        ]
        cache = Mock()

        result = MonthPaymentBuilderUtils.get_already_paid_amount(
            range_start=range_start,
            range_end=range_end,
            mandate_ref=mandate_ref,
            payment_type=product_type_name,
            generated_payments=set(),
            cache=cache,
        )

        self.assertEqual(Decimal("0"), result)

    @patch.object(TapirCache, "get_member_credits")
    @patch.object(TapirCache, "get_payments_by_mandate_ref_and_type")
    def test_getAlreadyPaidAmount_memberHasCreditOutsideOfTheRange_creditNotSubtracted(
        self,
        mock_get_payments_by_mandate_ref_and_type: Mock,
        mock_get_member_credits: Mock,
    ):
        range_start = datetime.date(year=2028, month=1, day=1)
        range_end = datetime.date(year=2028, month=1, day=31)
        mandate_ref = MandateReferenceFactory.build(ref="test_ref")
        product_type_name = "product_type_test_name"
        mock_get_payments_by_mandate_ref_and_type.return_value = set()
        mock_get_member_credits.return_value = [
            MemberCreditFactory.build(
                source=product_type_name,
                due_date=datetime.date(year=2028, month=2, day=1),
                amount=Decimal("15.77"),
                settled_on=timezone.now(),
            )
        ]
        cache = Mock()

        result = MonthPaymentBuilderUtils.get_already_paid_amount(
            range_start=range_start,
            range_end=range_end,
            mandate_ref=mandate_ref,
            payment_type=product_type_name,
            generated_payments=set(),
            cache=cache,
        )

        self.assertEqual(Decimal("0"), result)
