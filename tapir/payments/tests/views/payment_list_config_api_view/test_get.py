"""The filter options of the admin payments list ("Zahlungen" and "Auszahlungen")."""

from decimal import Decimal

from django.urls import reverse
from django.utils import timezone

from tapir.payments import config as payments_config
from tapir.wirgarten.models import MandateReference, Payment
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestPaymentListConfigApiViewGet(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.member = MemberFactory.create()
        self.mandate_reference = MandateReference.objects.create(
            ref="TEST-REF-1", member=self.member, start_ts=timezone.now()
        )

    def test_get_asAdmin_offersAllPaymentStatuses(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list_config_api"))

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [
                {
                    "id": Payment.PaymentStatus.OPEN,
                    "label": "Offen",
                },
                {
                    "id": Payment.PaymentStatus.EXPORTED,
                    "label": "An Bank gemeldet",
                },
                {
                    "id": Payment.PaymentStatus.PAID,
                    "label": "Bezahlt",
                },
            ],
            response.json()["statuses"],
        )

    def test_get_asAdmin_paymentsTab_typeFilterOmitsThePayoutType(self):
        # A payout exists, but it lives on its own tab.
        PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("-30.00"),
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("4.00"),
            type="Wartezeit-Gutschrift",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list_config_api"))

        self.assertStatusCode(response, 200)
        types = {option["id"] for option in response.json()["types"]}
        self.assertNotIn(payments_config.PAYMENT_TYPE_CREDIT_PAYOUT, types)
        self.assertIn("Wartezeit-Gutschrift", types)

    def test_get_asAdmin_payoutsTab_typeFilterOffersOnlyThePayoutType(self):
        # The tab offers exactly the types that occur; only a payout appears on it.
        PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("-30.00"),
            type=payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        PaymentFactory.create(
            mandate_ref=self.mandate_reference,
            amount=Decimal("4.00"),
            type="Wartezeit-Gutschrift",
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("payments:payment_list_payouts_config_api"))

        self.assertStatusCode(response, 200)
        self.assertEqual(
            [
                {
                    "id": payments_config.PAYMENT_TYPE_CREDIT_PAYOUT,
                    "label": "Auszahlung",
                }
            ],
            response.json()["types"],
        )
