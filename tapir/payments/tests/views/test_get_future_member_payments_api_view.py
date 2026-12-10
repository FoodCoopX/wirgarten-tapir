import datetime

from django.urls import reverse
from rest_framework import status
from tapir.mail.services.shortcuts import make_timezone_aware

from tapir.associations.tests.factories import (
    AssociationMembershipFactory,
    AssociationMembershipTypePriceFactory,
)
from tapir.configuration.models import TapirParameter
from tapir.payments.config import PAYMENT_TYPE_COOP_SHARES
from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.tests.factories import (
    MemberCreditFactory,
    PaymentExportExclusionPeriodFactory,
)
from tapir.utils.shortcuts import get_last_day_of_month
from tapir.wirgarten.constants import WEEKLY
from tapir.wirgarten.models import Member, Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    CoopShareTransactionFactory,
    MemberFactory,
    MemberPickupLocationFactory,
    SubscriptionFactory,
    GrowingPeriodFactory,
    ProductPriceFactory,
    PaymentFactory,
    MandateReferenceFactory,
    ProductCapacityFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestGetFutureMemberPaymentsAPIView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_START_DATE).update(
            value=datetime.date(year=2020, month=1, day=1)
        )

    def test_get_normalMemberGetsOwnPayments_returns200(self):
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)

    def test_get_default_responseContainsHelpTextSettings(self):
        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(value=5)
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)
        self.assertEqual(5, response.json()["help_text_settings"]["payment_due_day"])

    def test_get_normalMemberGetsOwnPaymentsButSelfViewIsDisabled_returns403(self):
        TapirParameter.objects.filter(
            key=ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS
        ).update(value=False)
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_normalMemberGetsPaymentsOfOtherMember_returns403(self):
        logged_in_member = MemberFactory.create(is_superuser=False)
        other_member = MemberFactory.create()
        self.client.force_login(logged_in_member)

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={other_member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 403)

    def test_get_adminUserGetsPaymentsOfOtherMember_returns200(self):
        logged_in_member = MemberFactory.create(is_superuser=True)
        other_member = MemberFactory.create()
        self.client.force_login(logged_in_member)

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={other_member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)

    def test_get_adminUserGetsPaymentsOfOtherMemberWithSelfViewDisabled_returns200Anyway(
        self,
    ):
        TapirParameter.objects.filter(
            key=ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS
        ).update(value=False)

        logged_in_member = MemberFactory.create(is_superuser=True)
        other_member = MemberFactory.create()
        self.client.force_login(logged_in_member)

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={other_member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)

    def test_get_paymentRhythmMonthly_generatesCorrectPayments(self):
        self.now = mock_timezone(self, now=datetime.datetime(year=2020, month=1, day=1))
        member = MemberFactory.create()
        self.client.force_login(member)
        MemberPickupLocationFactory.create(
            member=member,
            valid_from=datetime.date(year=2000, month=1, day=1),
        )

        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(
            value=15
        )
        TapirParameter.objects.filter(key=ParameterKeys.TRIAL_PERIOD_ENABLED).update(
            value=False
        )

        growing_period = GrowingPeriodFactory.create(
            start_date=self.now.date(),
            end_date=datetime.date(year=2020, month=12, day=31),
        )
        subscription = SubscriptionFactory.create(
            member=member,
            period=growing_period,
            quantity=1,
        )
        ProductPriceFactory.create(
            product=subscription.product, price=10, valid_from=self.now.date()
        )
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.MONTHLY,
            valid_from=self.now.date(),
        )

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)

        response_content = response.json()["payments"]

        self.assertEqual(
            12,
            len(response_content),
            "The should be a payment for each month of the growing period",
        )
        response_content.sort(
            key=lambda extended_payment: extended_payment["payment"]["due_date"]
        )
        for index, extended_payment in enumerate(response_content):
            self.assertEqual(10, extended_payment["payment"]["amount"])
            self.assertTrue(
                extended_payment["payment"]["calculation_explanation"].endswith(
                    "10,00 € monatlich (voller Monat)\nSumme: 10,00 €"
                )
            )
            self.assertEqual(
                datetime.date(year=2020, month=index + 1, day=15),
                datetime.datetime.strptime(
                    extended_payment["payment"]["due_date"], "%Y-%m-%d"
                ).date(),
            )
            self.assertEqual(
                datetime.date(year=2020, month=index + 1, day=1),
                datetime.datetime.strptime(
                    extended_payment["payment"]["subscription_payment_range_start"],
                    "%Y-%m-%d",
                ).date(),
            )
            self.assertEqual(
                get_last_day_of_month(datetime.date(year=2020, month=index + 1, day=1)),
                datetime.datetime.strptime(
                    extended_payment["payment"]["subscription_payment_range_end"],
                    "%Y-%m-%d",
                ).date(),
            )
            self.assertEqual([], extended_payment["coop_share_transactions"])
            self.assertEqual(1, len(extended_payment["subscriptions"]))
            self.assertEqual(
                subscription.id, extended_payment["subscriptions"][0]["id"]
            )

    def test_get_paymentRhythmQuarterly_generatesCorrectPayments(self):
        self.now = mock_timezone(
            self, now=datetime.datetime(year=2020, month=11, day=7)
        )
        member = MemberFactory.create()
        self.client.force_login(member)
        MemberPickupLocationFactory.create(
            member=member,
            valid_from=datetime.date(year=2000, month=1, day=1),
        )

        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(value=6)
        TapirParameter.objects.filter(
            key=ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL
        ).update(value=True)

        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2020, month=7, day=1),
            end_date=datetime.date(year=2021, month=6, day=30),
        )
        future_growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2021, month=7, day=1),
            end_date=datetime.date(year=2022, month=6, day=30),
        )
        subscription = SubscriptionFactory.create(
            member=member,
            period=growing_period,
            quantity=1,
        )
        ProductCapacityFactory.create(
            period=future_growing_period, product_type=subscription.product.type
        )

        ProductPriceFactory.create(
            product=subscription.product, price=10, valid_from=self.now.date()
        )
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.QUARTERLY,
            valid_from=datetime.date(year=2020, month=1, day=1),
        )

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)
        response_content = response.json()["payments"]
        response_content.sort(
            key=lambda extended_payment: extended_payment["payment"]["due_date"]
        )
        self.assertEqual(
            5,
            len(response_content),
        )

        expected_due_dates = [
            "2020-11-06",
            "2021-01-06",
            "2021-04-06",
            "2021-07-06",
            "2021-10-06",
        ]
        expected_ranges = [
            ("2020-10-01", "2020-12-31"),
            ("2021-01-01", "2021-03-31"),
            ("2021-04-01", "2021-06-30"),
            ("2021-07-01", "2021-09-30"),
            ("2021-10-01", "2021-12-31"),
        ]

        for index, extended_payment in enumerate(response_content):
            self.assertEqual(30, extended_payment["payment"]["amount"])
            self.assertEqual(
                expected_due_dates[index], extended_payment["payment"]["due_date"]
            )
            self.assertEqual(
                expected_ranges[index],
                (
                    extended_payment["payment"]["subscription_payment_range_start"],
                    extended_payment["payment"]["subscription_payment_range_end"],
                ),
            )
            self.assertEqual([], extended_payment["coop_share_transactions"])
            self.assertEqual(1, len(extended_payment["subscriptions"]))

    def test_get_somePaymentsAlreadyExist_existingPaymentsTakenIntoAccount(self):
        self.now = mock_timezone(
            self, now=datetime.datetime(year=2020, month=11, day=7)
        )
        member = MemberFactory.create()
        self.client.force_login(member)
        MemberPickupLocationFactory.create(
            member=member,
            valid_from=datetime.date(year=2000, month=1, day=1),
        )

        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(value=6)
        TapirParameter.objects.filter(
            key=ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL
        ).update(value=True)

        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2020, month=7, day=1),
            end_date=datetime.date(year=2021, month=6, day=30),
        )
        future_growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2021, month=7, day=1),
            end_date=datetime.date(year=2022, month=6, day=30),
        )
        mandate_ref = MandateReferenceFactory.create(member=member)
        subscription = SubscriptionFactory.create(
            member=member,
            period=growing_period,
            quantity=1,
            mandate_ref=mandate_ref,
        )
        ProductCapacityFactory.create(
            product_type=subscription.product.type, period=future_growing_period
        )

        ProductPriceFactory.create(
            product=subscription.product, price=10, valid_from=self.now.date()
        )
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.QUARTERLY,
            valid_from=datetime.date(year=2020, month=1, day=1),
        )

        PaymentFactory.create(
            mandate_ref=mandate_ref,
            amount=12.5,
            status="EXPORTED",
            due_date=datetime.date(year=2020, month=10, day=6),
            subscription_payment_range_start=datetime.date(year=2020, month=10, day=1),
            subscription_payment_range_end=datetime.date(year=2020, month=10, day=31),
            type=subscription.product.type.name,
        )

        PaymentFactory.create(
            mandate_ref=mandate_ref,
            amount=30,
            status="OPEN",
            due_date=datetime.date(year=2021, month=1, day=6),
            subscription_payment_range_start=datetime.date(year=2021, month=1, day=1),
            subscription_payment_range_end=datetime.date(year=2021, month=3, day=31),
            type=subscription.product.type.name,
        )

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)
        response_content = response.json()["payments"]
        response_content.sort(
            key=lambda extended_payment: extended_payment["payment"]["due_date"]
        )

        self.assertEqual(
            5,
            len(response_content),
        )

        expected_amounts = [
            17.5,  # in the first rhythm period, 12.5 have already been paid
            30,  # in this rhythm period, the payment already exist and covers the full period.
            30,
            30,
            30,
        ]
        expected_due_dates = [
            "2020-11-06",
            "2021-01-06",
            "2021-04-06",
            "2021-07-06",
            "2021-10-06",
        ]
        expected_ranges = [
            ("2020-10-01", "2020-12-31"),
            ("2021-01-01", "2021-03-31"),
            ("2021-04-01", "2021-06-30"),
            ("2021-07-01", "2021-09-30"),
            ("2021-10-01", "2021-12-31"),
        ]

        for index, extended_payment in enumerate(response_content):
            self.assertEqual(
                expected_amounts[index], extended_payment["payment"]["amount"]
            )
            self.assertEqual(
                expected_due_dates[index], extended_payment["payment"]["due_date"]
            )
            self.assertEqual(
                expected_ranges[index],
                (
                    extended_payment["payment"]["subscription_payment_range_start"],
                    extended_payment["payment"]["subscription_payment_range_end"],
                ),
            )
            self.assertEqual([], extended_payment["coop_share_transactions"])
            self.assertEqual(1, len(extended_payment["subscriptions"]))

    def test_get_subscriptionInTrial_trialPeriodGetsPaidMonthly(self):
        self.now = mock_timezone(
            self, now=datetime.datetime(year=2020, month=9, day=27)
        )
        member = MemberFactory.create()
        self.client.force_login(member)
        MemberPickupLocationFactory.create(
            member=member,
            valid_from=datetime.date(year=2000, month=1, day=1),
        )

        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(value=6)
        TapirParameter.objects.filter(
            key=ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL
        ).update(value=True)
        TapirParameter.objects.filter(key=ParameterKeys.TRIAL_PERIOD_ENABLED).update(
            value=True
        )
        TapirParameter.objects.filter(key=ParameterKeys.TRIAL_PERIOD_DURATION).update(
            value=6  # 6 weeks so that the trial period overlaps over 2 months
        )

        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2020, month=1, day=1),
            end_date=datetime.date(year=2020, month=12, day=31),
        )
        subscription = SubscriptionFactory.create(
            member=member,
            period=growing_period,
            quantity=1,
            start_date=datetime.date(year=2020, month=9, day=1),
            product__type__delivery_cycle=WEEKLY[0],
        )

        ProductPriceFactory.create(
            product=subscription.product, price=10, valid_from=self.now.date()
        )
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.SEMIANNUALLY,
            valid_from=datetime.date(year=2020, month=1, day=1),
        )

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)
        response_content = response.json()["payments"]
        response_content.sort(
            key=lambda extended_payment: (
                extended_payment["payment"]["due_date"],
                extended_payment["payment"]["subscription_payment_range_start"],
            )
        )

        self.assertEqual(
            3,
            len(response_content),
        )

        expected_amounts = [
            10,
            10,
            20,
        ]
        expected_due_dates = [
            "2020-10-06",
            "2020-11-06",
            "2020-11-06",
        ]
        expected_ranges = [
            ("2020-09-01", "2020-09-30"),  # first month of trial
            ("2020-10-01", "2020-10-31"),  # second month of trial
            ("2020-11-01", "2020-12-31"),  # range for the non-trial part
        ]

        for index, extended_payment in enumerate(response_content):
            self.assertEqual(
                expected_amounts[index], extended_payment["payment"]["amount"]
            )
            self.assertEqual(
                expected_due_dates[index], extended_payment["payment"]["due_date"]
            )
            self.assertEqual(
                expected_ranges[index],
                (
                    extended_payment["payment"]["subscription_payment_range_start"],
                    extended_payment["payment"]["subscription_payment_range_end"],
                ),
            )
            self.assertEqual([], extended_payment["coop_share_transactions"])
            self.assertEqual(1, len(extended_payment["subscriptions"]))

    def test_get_subscriptionIsCancelled_noPaymentsGeneratedAfterEndDate(self):
        self.now = mock_timezone(self, now=datetime.datetime(year=2020, month=7, day=1))
        member = MemberFactory.create()
        self.client.force_login(member)
        MemberPickupLocationFactory.create(
            member=member,
            valid_from=datetime.date(year=2000, month=1, day=1),
        )

        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(
            value=15
        )

        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2020, month=1, day=1),
            end_date=datetime.date(year=2020, month=12, day=31),
        )
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2021, month=1, day=1),
            end_date=datetime.date(year=2021, month=12, day=31),
        )
        subscription = SubscriptionFactory.create(
            member=member,
            period=growing_period,
            quantity=1,
            product__type__delivery_cycle=WEEKLY[0],
            cancellation_ts=make_timezone_aware(
                datetime.datetime(year=2020, month=6, day=16)
            ),
            end_date=datetime.date(year=2020, month=8, day=31),
        )
        ProductPriceFactory.create(
            product=subscription.product, price=10, valid_from=self.now.date()
        )
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.MONTHLY,
            valid_from=self.now.date(),
        )

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)

        response_content = response.json()["payments"]

        self.assertEqual(
            2,
            len(response_content),
        )
        response_content.sort(
            key=lambda extended_payment: extended_payment["payment"]["due_date"]
        )
        expected_due_dates = [
            "2020-07-15",
            "2020-08-15",
        ]
        for index, extended_payment in enumerate(response_content):
            self.assertEqual(10, extended_payment["payment"]["amount"])
            self.assertEqual(
                expected_due_dates[index],
                extended_payment["payment"]["due_date"],
            )

    def test_get_somePastPaymentsAreStillDue_includesThosePayments(self):
        self.now = mock_timezone(self, now=datetime.datetime(year=2020, month=7, day=1))
        member = MemberFactory.create()
        self.client.force_login(member)
        MemberPickupLocationFactory.create(
            member=member,
            valid_from=datetime.date(year=2000, month=1, day=1),
        )

        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(
            value=15
        )

        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2020, month=1, day=1),
            end_date=datetime.date(year=2020, month=12, day=31),
        )
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2021, month=1, day=1),
            end_date=datetime.date(year=2021, month=12, day=31),
        )
        subscription = SubscriptionFactory.create(
            member=member,
            period=growing_period,
            quantity=1,
            product__type__delivery_cycle=WEEKLY[0],
            cancellation_ts=make_timezone_aware(
                datetime.datetime(year=2020, month=6, day=16)
            ),
            end_date=datetime.date(year=2020, month=8, day=31),
        )
        ProductPriceFactory.create(
            product=subscription.product, price=10, valid_from=self.now.date()
        )
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.MONTHLY,
            valid_from=self.now.date(),
        )
        PaymentFactory.create(
            mandate_ref__member=member,
            status="OPEN",
            due_date=datetime.date(year=2020, month=2, day=15),
            amount=15,
        )

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)

        response_content = response.json()["payments"]

        self.assertEqual(
            3,
            len(response_content),
        )
        response_content.sort(
            key=lambda extended_payment: extended_payment["payment"]["due_date"]
        )
        expected_amounts = [
            15,
            10,
            10,
        ]
        expected_due_dates = [
            "2020-02-15",
            "2020-07-15",
            "2020-08-15",
        ]
        for index, extended_payment in enumerate(response_content):
            self.assertEqual(
                expected_amounts[index], extended_payment["payment"]["amount"]
            )
            self.assertEqual(
                expected_due_dates[index],
                extended_payment["payment"]["due_date"],
            )

    def test_get_coopSharePaymentsExisting_includesThosePayment(self):
        self.now = mock_timezone(self, now=datetime.datetime(year=2020, month=7, day=1))
        member = MemberFactory.create()
        self.client.force_login(member)
        MemberPickupLocationFactory.create(
            member=member,
            valid_from=datetime.date(year=2000, month=1, day=1),
        )

        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(
            value=15
        )

        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2020, month=1, day=1),
            end_date=datetime.date(year=2020, month=12, day=31),
        )
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2021, month=1, day=1),
            end_date=datetime.date(year=2021, month=12, day=31),
        )
        subscription = SubscriptionFactory.create(
            member=member,
            period=growing_period,
            quantity=1,
            product__type__delivery_cycle=WEEKLY[0],
            cancellation_ts=make_timezone_aware(
                datetime.datetime(year=2020, month=6, day=16)
            ),
            end_date=datetime.date(year=2020, month=8, day=31),
        )
        ProductPriceFactory.create(
            product=subscription.product, price=10, valid_from=self.now.date()
        )
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.MONTHLY,
            valid_from=self.now.date(),
        )
        PaymentFactory.create(
            mandate_ref__member=member,
            status="OPEN",
            due_date=datetime.date(year=2020, month=10, day=15),
            amount=50,
            type="Genossenschaftsanteile",
        )

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)

        response_content = response.json()["payments"]

        self.assertEqual(
            3,
            len(response_content),
        )
        response_content.sort(
            key=lambda extended_payment: extended_payment["payment"]["due_date"]
        )
        expected_amounts = [10, 10, 50]
        expected_due_dates = [
            "2020-07-15",
            "2020-08-15",
            "2020-10-15",
        ]
        for index, extended_payment in enumerate(response_content):
            self.assertEqual(
                expected_amounts[index], extended_payment["payment"]["amount"]
            )
            self.assertEqual(
                expected_due_dates[index],
                extended_payment["payment"]["due_date"],
            )

    def test_get_coopShareInstalments_includesInstalmentNumberAndCount(self):
        mock_timezone(self, now=datetime.datetime(year=2020, month=7, day=1))
        member = MemberFactory.create()
        self.client.force_login(member)
        transaction = CoopShareTransactionFactory.create(member=member, quantity=2)
        for instalment_number in [1, 2, 3]:
            PaymentFactory.create(
                mandate_ref__member=member,
                status="OPEN",
                due_date=datetime.date(year=2020, month=7 + instalment_number, day=15),
                amount=20,
                type="Genossenschaftsanteile",
                coop_share_transaction=transaction,
                instalment_number=instalment_number,
            )

        url = reverse("payments:member_future_payments")
        response = self.client.get(f"{url}?member_id={member.id}")

        self.assertStatusCode(response, 200)
        extended_payments = sorted(
            response.json()["payments"],
            key=lambda extended_payment: extended_payment["payment"]["due_date"],
        )
        self.assertEqual(
            [1, 2, 3],
            [p["payment"]["instalment_number"] for p in extended_payments],
        )
        for extended_payment in extended_payments:
            self.assertEqual(3, extended_payment["number_of_instalments"])
            self.assertEqual(
                [transaction.id],
                [t["id"] for t in extended_payment["coop_share_transactions"]],
            )

    def test_get_paymentStartDateIsInTheFuture_generatesPaymentsAfterStartDateOnly(
        self,
    ):
        self.now = mock_timezone(self, now=datetime.datetime(year=2020, month=1, day=1))
        member = MemberFactory.create()
        self.client.force_login(member)
        MemberPickupLocationFactory.create(
            member=member,
            valid_from=datetime.date(year=2000, month=1, day=1),
        )

        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_DUE_DAY).update(
            value=15
        )
        TapirParameter.objects.filter(key=ParameterKeys.TRIAL_PERIOD_ENABLED).update(
            value=False
        )
        TapirParameter.objects.filter(key=ParameterKeys.PAYMENT_START_DATE).update(
            value=datetime.date(year=2020, month=4, day=1)
        )

        growing_period = GrowingPeriodFactory.create(
            start_date=self.now.date(),
            end_date=datetime.date(year=2020, month=12, day=31),
        )
        subscription = SubscriptionFactory.create(
            member=member,
            period=growing_period,
            quantity=1,
        )
        ProductPriceFactory.create(
            product=subscription.product, price=10, valid_from=self.now.date()
        )
        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.MONTHLY,
            valid_from=self.now.date(),
        )

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)

        response_content = response.json()["payments"]

        self.assertEqual(
            9,
            len(response_content),
            "The should be a payments for each month but starting from April",
        )
        response_content.sort(
            key=lambda extended_payment: extended_payment["payment"]["due_date"]
        )
        for index, extended_payment in enumerate(response_content):
            self.assertEqual(10, extended_payment["payment"]["amount"])
            self.assertEqual(
                datetime.date(
                    year=2020, month=index + 1 + 3, day=15
                ),  # +3 is the offset because we start in April
                datetime.datetime.strptime(
                    extended_payment["payment"]["due_date"], "%Y-%m-%d"
                ).date(),
            )
            self.assertEqual(
                datetime.date(year=2020, month=index + 1 + 3, day=1),
                datetime.datetime.strptime(
                    extended_payment["payment"]["subscription_payment_range_start"],
                    "%Y-%m-%d",
                ).date(),
            )
            self.assertEqual(
                get_last_day_of_month(
                    datetime.date(year=2020, month=index + 1 + 3, day=1)
                ),
                datetime.datetime.strptime(
                    extended_payment["payment"]["subscription_payment_range_end"],
                    "%Y-%m-%d",
                ).date(),
            )
            self.assertEqual([], extended_payment["coop_share_transactions"])
            self.assertEqual(1, len(extended_payment["subscriptions"]))
            self.assertEqual(
                subscription.id, extended_payment["subscriptions"][0]["id"]
            )

    def test_get_memberHasAssociationMembership_returnsCorrectPayments(self):
        self.now = mock_timezone(
            self, now=datetime.datetime(year=2020, month=8, day=12)
        )
        member = MemberFactory.create()
        self.client.force_login(member)

        self._set_parameter(key=ParameterKeys.PAYMENT_DUE_DAY, value=15)
        self._set_parameter(
            key=ParameterKeys.PAYMENT_START_DATE,
            value=datetime.date(year=2020, month=4, day=1),
        )

        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2020, month=1, day=1),
        )
        GrowingPeriodFactory.create(
            start_date=datetime.date(year=2021, month=1, day=1),
        )

        membership_1 = AssociationMembershipFactory.create(
            member=member,
            start_date=datetime.date(year=2020, month=1, day=1),
            end_date=datetime.date(year=2021, month=5, day=31),
        )
        AssociationMembershipTypePriceFactory.create(
            type=membership_1.type,
            valid_from=datetime.date(year=2020, month=1, day=1),
            price=10,
        )
        AssociationMembershipTypePriceFactory.create(
            type=membership_1.type,
            valid_from=datetime.date(year=2021, month=3, day=1),
            price=15,
        )
        membership_2 = AssociationMembershipFactory.create(
            member=member,
            start_date=datetime.date(year=2021, month=6, day=1),
            end_date=None,
        )

        MemberPaymentRhythm.objects.create(
            member=member,
            rhythm=MemberPaymentRhythm.Rhythm.SEMIANNUALLY,
            valid_from=datetime.date(year=2020, month=1, day=1),
        )

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)

        response_content = response.json()["payments"]
        self.assertEqual(2, len(response_content))
        extended_payment_2020 = response_content[0]
        self.assertEqual("2020-08-15", extended_payment_2020["payment"]["due_date"])
        self.assertEqual(60, extended_payment_2020["payment"]["amount"])
        self.assertEqual(1, len(extended_payment_2020["association_memberships"]))
        self.assertEqual(
            membership_1.id, extended_payment_2020["association_memberships"][0]["id"]
        )

        extended_payment_2021 = response_content[1]
        self.assertEqual("2021-01-15", extended_payment_2021["payment"]["due_date"])
        self.assertEqual(
            65, extended_payment_2021["payment"]["amount"]
        )  # Jan and Fe cost 10/month, Mar Apr May cost 15/month, Jun is free
        self.assertEqual(2, len(extended_payment_2021["association_memberships"]))
        self.assertEqual(
            membership_1.id, extended_payment_2021["association_memberships"][0]["id"]
        )
        self.assertEqual(
            membership_2.id, extended_payment_2021["association_memberships"][1]["id"]
        )

    def test_get_memberHasSettledCredit_settledCreditIsNotReturned(self):
        mock_timezone(test=self, now=datetime.datetime(year=2021, month=5, day=1))
        member = MemberFactory.create()
        self.client.force_login(member)

        settled_credit = MemberCreditFactory.create(
            member=member,
            due_date=datetime.date(year=2021, month=6, day=1),
            settled_on=datetime.datetime(
                year=2021, month=5, day=1, tzinfo=datetime.timezone.utc
            ),
        )
        unsettled_credit = MemberCreditFactory.create(
            member=member,
            due_date=datetime.date(year=2021, month=7, day=1),
            settled_on=None,
        )

        url = reverse("payments:member_future_payments")
        url = f"{url}?member_id={member.id}"
        response = self.client.get(url)

        self.assertStatusCode(response, 200)
        returned_credit_ids = {credit["id"] for credit in response.json()["credits"]}
        self.assertEqual({str(unsettled_credit.id)}, returned_credit_ids)

    def test_get_memberHasExclusionPeriod_onlyPaymentsInsidePeriodAreFlagged(self):
        mock_timezone(self, now=datetime.datetime(year=2020, month=1, day=1))
        self._set_parameter(
            key=ParameterKeys.PAYMENT_EXPORT_EXCLUSION_ENABLED, value=True
        )
        member = self._create_member_with_payments()
        PaymentExportExclusionPeriodFactory.create(
            member=member,
            start_date=datetime.date(year=2020, month=3, day=1),
            end_date=datetime.date(year=2020, month=5, day=31),
        )

        self.assertEqual(
            {
                ("2020-02-15", "Gemüse"): False,
                ("2020-03-15", "Gemüse"): True,
                ("2020-03-15", PAYMENT_TYPE_COOP_SHARES): False,
                ("2020-06-15", "Gemüse"): False,
            },
            self._get_excluded_flags(member=member),
        )

    def test_get_featureDisabled_noPaymentIsFlagged(self):
        mock_timezone(self, now=datetime.datetime(year=2020, month=1, day=1))
        self._set_parameter(
            key=ParameterKeys.PAYMENT_EXPORT_EXCLUSION_ENABLED, value=False
        )
        member = self._create_member_with_payments()
        PaymentExportExclusionPeriodFactory.create(
            member=member,
            start_date=datetime.date(year=2020, month=1, day=1),
            end_date=None,
        )

        self.assertEqual(
            {
                ("2020-02-15", "Gemüse"): False,
                ("2020-03-15", "Gemüse"): False,
                ("2020-03-15", PAYMENT_TYPE_COOP_SHARES): False,
                ("2020-06-15", "Gemüse"): False,
            },
            self._get_excluded_flags(member=member),
        )

    @staticmethod
    def _create_member_with_payments() -> Member:
        mandate_ref = MandateReferenceFactory.create()
        for due_date, payment_type in [
            (datetime.date(year=2020, month=2, day=15), "Gemüse"),
            (datetime.date(year=2020, month=3, day=15), "Gemüse"),
            (datetime.date(year=2020, month=3, day=15), PAYMENT_TYPE_COOP_SHARES),
            (datetime.date(year=2020, month=6, day=15), "Gemüse"),
        ]:
            PaymentFactory.create(
                mandate_ref=mandate_ref,
                due_date=due_date,
                type=payment_type,
                status=Payment.PaymentStatus.OPEN,
                transaction=None,
            )
        return mandate_ref.member

    def _get_excluded_flags(self, member: Member) -> dict[tuple[str, str], bool]:
        self._login_as_admin()
        response = self.client.get(
            reverse("payments:member_future_payments"),
            query_params={"member_id": member.id},
        )
        self.assertStatusCode(response, 200)
        return {
            (
                extended_payment["payment"]["due_date"],
                extended_payment["payment"]["type"],
            ): extended_payment["excluded_from_export"]
            for extended_payment in response.json()["payments"]
        }
