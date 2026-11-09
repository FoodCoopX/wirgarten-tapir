import datetime
from decimal import Decimal

from django.urls import reverse

from tapir.invoice.services.invoice_builder import CREDIT_SOURCE_ADMIN
from tapir.payments.models import MemberCredit
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_today


class TestMemberCreditCreateApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def build_create_data(self, member) -> dict:
        return {
            "due_date": (get_today(cache={}) + datetime.timedelta(days=30)).isoformat(),
            "member_id": member.id,
            "amount": 127.76,
            "purpose": "test purpose",
            "comment": "test comment",
        }

    def test_get_normalMemberTriesToAccess_returns403(self):
        member = MemberFactory.create(is_superuser=False)
        self.client.force_login(member)

        response = self.client.post(reverse("payments:member_credit_create"))

        self.assertStatusCode(response, 403)

    def test_post_asAdmin_createsTheCreditAndPaysItOut(self):
        user = MemberFactory.create(is_superuser=True)
        target = MemberFactory.create()
        self.client.force_login(user)

        response = self.client.post(
            reverse("payments:member_credit_create"),
            data=self.build_create_data(member=target),
        )

        self.assertStatusCode(response, 200)

        self.assertEqual(1, MemberCredit.objects.count())
        member_credit = MemberCredit.objects.get()
        self.assertEqual(Decimal("127.76"), member_credit.amount)
        self.assertEqual(target.id, member_credit.member_id)
        self.assertEqual("test purpose", member_credit.purpose)
        self.assertEqual("test comment", member_credit.comment)
        self.assertEqual(CREDIT_SOURCE_ADMIN, member_credit.source)
        self.assertIsNotNone(member_credit.settled_on)
        self.assertIsNotNone(member_credit.payout_payment)
        self.assertEqual(Decimal("-127.76"), member_credit.payout_payment.amount)
        self.assertEqual("Auszahlung", member_credit.payout_payment.type)

    def test_post_dueDateInThePast_returns400AndCreatesNothing(self):
        user = MemberFactory.create(is_superuser=True)
        target = MemberFactory.create()
        self.client.force_login(user)
        data = self.build_create_data(member=target)
        data["due_date"] = (
            get_today(cache={}) - datetime.timedelta(days=1)
        ).isoformat()

        response = self.client.post(reverse("payments:member_credit_create"), data=data)

        self.assertStatusCode(response, 400)
        self.assertEqual(0, MemberCredit.objects.count())

    def test_post_amountNotPositive_returns400WithAReadableMessage(self):
        user = MemberFactory.create(is_superuser=True)
        target = MemberFactory.create()
        self.client.force_login(user)
        data = self.build_create_data(member=target)
        data["amount"] = 0

        response = self.client.post(reverse("payments:member_credit_create"), data=data)

        self.assertStatusCode(response, 400)
        self.assertEqual(
            ["Der Wert einer Gutschrift muss größer als 0 sein."],
            response.json()["amount"],
        )
        self.assertEqual(0, MemberCredit.objects.count())

    def test_post_missingPurpose_returns400WithAReadableMessage(self):
        user = MemberFactory.create(is_superuser=True)
        member = MemberFactory.create()
        self.client.force_login(user)
        data = self.build_create_data(member=member)
        del data["purpose"]

        response = self.client.post(reverse("payments:member_credit_create"), data=data)

        self.assertStatusCode(response, 400)
        self.assertEqual(
            ["Bitte geben Sie einen Verwendungszweck an."],
            response.data["purpose"],
        )
        self.assertEqual(0, MemberCredit.objects.count())
