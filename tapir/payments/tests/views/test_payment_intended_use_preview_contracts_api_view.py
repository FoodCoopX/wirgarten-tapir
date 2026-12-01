import datetime

from django.urls import reverse

from tapir.payments.config import IntendedUseTokens, PAYMENT_TYPE_ASSOCIATION_DEPOSIT
from tapir.payments.views import PaymentIntendedUsePreviewContractsApiView
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    PaymentFactory,
    ProductFactory,
    ProductPriceFactory,
    ProductTypeFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestPaymentIntendedUsePreviewContractsApiView(TapirIntegrationTest):
    URL_NAME = "payments:intended_use_preview_contracts"

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        product_type = ProductTypeFactory.create(name="ProductType")
        ProductFactory.create(name="ProductA", type=product_type)
        ProductFactory.create(name="ProductB", type=product_type)

    def test_get_loggedInAsNormalMember_returns403(self):
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)

        response = self.client.get(reverse(self.URL_NAME))

        self.assertStatusCode(response, 403)

    def test_get_newPatternLongerThanMaxLength_returnsWarning(self):
        self._login_as_admin()

        response = self.client.get(
            reverse(self.URL_NAME) + f"?pattern_old=X&pattern_new={"X" * 141}"
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            "Der feste Text der Vorlage ist zu lang: In mindestens einer Vorschau wurde der Verwendungszweck auf 140 Zeichen gekürzt.",
            response.json()["warning"],
        )

    def test_get_onlyOldPatternLongerThanMaxLength_noWarning(self):
        self._login_as_admin()

        response = self.client.get(
            reverse(self.URL_NAME) + f"?pattern_old={"X" * 141}&pattern_new=X"
        )

        self.assertStatusCode(response, 200)
        self.assertEqual("", response.json()["warning"])

    def test_get_loggedInAsAdmin_returns200(self):
        self._login_as_admin()

        response = self.client.get(reverse(self.URL_NAME))

        self.assertStatusCode(response, 200)

    def test_get_dbIsEmpty_responseContainsTwoFakeMembers(self):
        self._login_as_admin()

        response = self.client.get(
            reverse(self.URL_NAME) + "?pattern_old={vorname}&pattern_new={vorname}"
        )

        self.assertStatusCode(response, 200)
        data = response.json()
        self.assertEqual("Maximilian", data["members"][0]["first_name"])
        self.assertEqual("John", data["members"][1]["first_name"])
        self.assertEqual(["Maximilian", "John"], data["previews_old"])
        self.assertEqual(["Maximilian", "John"], data["previews_new"])

    def test_get_dbIsEmpty_longFakeMemberHasOneContractPerProductType(self):
        self._login_as_admin()
        other_type = ProductTypeFactory.create(name="OtherType")
        ProductFactory.create(name="Short", type=other_type)
        ProductFactory.create(name="LongestName", type=other_type)

        response = self.client.get(
            reverse(self.URL_NAME) + "?pattern_old=&pattern_new={vertragsliste}"
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            ["13×LongestName, 13×ProductB", "1×Short"], response.json()["previews_new"]
        )

    def test_get_contractListTooLongForLongFakeMember_contractListShortened(self):
        self._login_as_admin()
        other_type = ProductTypeFactory.create(name="OtherType")
        ProductFactory.create(name="LongestName", type=other_type)
        prefix = "X" * 120

        response = self.client.get(
            reverse(self.URL_NAME)
            + f"?pattern_old=&pattern_new={prefix} {{vertragsliste}}"
        )

        self.assertStatusCode(response, 200)
        self.assertEqual(
            f"{prefix} 13×LongestName u.a.", response.json()["previews_new"][0]
        )
        self.assertEqual("", response.json()["warning"])

    def test_get_patternExactlyMaxLength_returnsFullPreviewWithoutError(self):
        self._login_as_admin()
        pattern = "X" * 140

        response = self.client.get(
            reverse(self.URL_NAME) + f"?pattern_old={pattern}&pattern_new={pattern}"
        )

        self.assertStatusCode(response, 200)
        data = response.json()
        self.assertEqual("", data["error"])
        self.assertEqual([pattern for _ in data["previews_new"]], data["previews_new"])

    def test_get_patternLongerThanMaxLength_returnsTruncatedPreviews(self):
        self._login_as_admin()
        too_long = "X" * 141

        response = self.client.get(
            reverse(self.URL_NAME) + f"?pattern_old={too_long}&pattern_new={too_long}"
        )

        self.assertStatusCode(response, 200)
        self.assertEqual("", response.json()["error"])
        self.assertEqual(["X" * 140, "X" * 140], response.json()["previews_new"])

    def test_get_default_returnsTokenListWithCommonAndContractTokens(self):
        self._login_as_admin()

        response = self.client.get(reverse(self.URL_NAME))

        self.assertStatusCode(response, 200)
        expected_tokens = sorted(IntendedUseTokens.COMMON_TOKENS) + sorted(
            IntendedUseTokens.CONTRACT_TOKENS
        )
        self.assertEqual(expected_tokens, response.json()["tokens"])

    def test_get_realPaymentsExist_realPaymentIncludedInResponse(self):
        mock_timezone(test=self, now=datetime.datetime(2026, 6, 1))
        self._login_as_admin()

        period = GrowingPeriodFactory.create(
            start_date=datetime.date(2026, 6, 1),
            end_date=datetime.date(2027, 5, 31),
        )
        member = MemberFactory.create(first_name="Julius", last_name="Caesar")
        subscription = SubscriptionFactory.create(
            member=member,
            period=period,
        )
        ProductPriceFactory.create(
            product=subscription.product,
            valid_from=datetime.date(2026, 1, 1),
            price=10,
        )
        PaymentFactory.create(
            mandate_ref__member=member,
            due_date=datetime.date(2026, 6, 15),
            subscription_payment_range_start=datetime.date(2026, 6, 1),
            subscription_payment_range_end=datetime.date(2026, 6, 30),
        )

        response = self.client.get(
            reverse(self.URL_NAME) + "?pattern_old={vorname}&pattern_new={nachname}"
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertEqual(
            ["Maximilian", "John", "Julius"], response_content["previews_old"]
        )
        self.assertEqual(
            ["Mustermann", "Doe", "Caesar"], response_content["previews_new"]
        )
        self.assertEqual("", response_content["error"])
        self.assertEqual(member.id, response_content["members"][2]["id"])

    def test_get_everySubscriptionStartsAfterToday_viewDoesntCrash(self):
        now = mock_timezone(test=self, now=datetime.datetime(2026, 6, 1))
        self._login_as_admin()

        period = GrowingPeriodFactory.create(
            start_date=datetime.date(2026, 6, 1),
            end_date=datetime.date(2027, 5, 31),
        )
        member = MemberFactory.create(first_name="Julius", last_name="Caesar")
        subscription = SubscriptionFactory.create(
            member=member,
            period=period,
            start_date=now.date() + datetime.timedelta(days=10),
        )
        ProductPriceFactory.create(
            product=subscription.product,
            valid_from=datetime.date(2026, 1, 1),
            price=10,
        )
        PaymentFactory.create(
            mandate_ref__member=member,
            due_date=datetime.date(2026, 6, 15),
            subscription_payment_range_start=datetime.date(2026, 6, 1),
            subscription_payment_range_end=datetime.date(2026, 6, 30),
        )

        response = self.client.get(
            reverse(self.URL_NAME) + "?pattern_old={vorname}&pattern_new={nachname}"
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertEqual(
            ["Maximilian", "John", "Julius"], response_content["previews_old"]
        )
        self.assertEqual(
            ["Mustermann", "Doe", "Caesar"], response_content["previews_new"]
        )
        self.assertEqual("", response_content["error"])
        self.assertEqual(member.id, response_content["members"][2]["id"])

    def test_getRandomPayments_depositSharesMandate_excludesDepositFromContractTotal(
        self,
    ):
        mock_timezone(test=self, now=datetime.datetime(2026, 6, 1))
        subscription = SubscriptionFactory.create(start_date=datetime.date(2026, 6, 1))
        contract = PaymentFactory.create(
            mandate_ref__member=subscription.member,
            due_date=datetime.date(2026, 6, 15),
            amount=100,
            type="Gemüse",
            subscription_payment_range_start=datetime.date(2026, 6, 1),
            subscription_payment_range_end=datetime.date(2026, 6, 30),
        )
        PaymentFactory.create(
            mandate_ref=contract.mandate_ref,
            due_date=contract.due_date,
            amount=200,
            type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT,
        )

        payments = PaymentIntendedUsePreviewContractsApiView._get_random_payments(
            cache={}
        )

        self.assertEqual(1, len(payments))
        self.assertEqual(100, payments[0].amount)
