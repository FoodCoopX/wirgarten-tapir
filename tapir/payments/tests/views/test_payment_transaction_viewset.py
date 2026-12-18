from django.urls import reverse
from rest_framework import status

from tapir.payments.config import PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    PaymentTransactionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestPaymentTransactionViewSet(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        cls.payout_transaction = PaymentTransactionFactory.create(
            type=PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT
        )
        cls.direct_debit_transaction = PaymentTransactionFactory.create(
            type="Lastschriften"
        )

    def test_get_loggedInAsNormalMember_returns403(self):
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)

        response = self.client.get(
            reverse("payments:payment_transactions-list"),
            HTTP_ACCEPT="application/json",
        )

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_default_returnsAllPaymentTransactions(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)

        response = self.client.get(
            reverse("payments:payment_transactions-list"),
            HTTP_ACCEPT="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        transaction_types = self._transaction_types(response)
        self.assertIn(PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT, transaction_types)
        self.assertIn(self.direct_debit_transaction.type, transaction_types)

    def test_get_kindPayout_returnsOnlyCreditPayouts(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)

        response = self.client.get(
            reverse("payments:payment_transactions-list"),
            {"kind": "payout"},
            HTTP_ACCEPT="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(
            {PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT}, self._transaction_types(response)
        )

    def test_get_kindDirectDebit_returnsNoCreditPayouts(self):
        member = MemberFactory.create(is_superuser=True)
        self.client.force_login(member)

        response = self.client.get(
            reverse("payments:payment_transactions-list"),
            {"kind": "direct_debit"},
            HTTP_ACCEPT="application/json",
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        transaction_types = self._transaction_types(response)
        self.assertIn(self.direct_debit_transaction.type, transaction_types)
        self.assertNotIn(PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT, transaction_types)

    def _transaction_types(self, response):
        # The viewset sets LimitOffsetPagination but the project configures no page size, so
        # without a ?limit the endpoint answers with the plain list.
        return {transaction["type"] for transaction in response.json()}
