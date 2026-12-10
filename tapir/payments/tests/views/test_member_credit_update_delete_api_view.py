import datetime
from decimal import Decimal

from django.urls import reverse

from tapir.payments.config import PAYMENT_TYPE_CREDIT_PAYOUT
from tapir.payments.models import MemberCredit
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_today


class TestMemberCreditUpdateDeleteApiView(TapirIntegrationTest):
    """A credit may be changed or deleted while its payout is still open and undocumented."""

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.admin = MemberFactory.create(is_superuser=True)
        self.member = MemberFactory.create()
        self.due_date = get_today(cache={}) + datetime.timedelta(days=30)

    def build_credit(self, payout_status: str | None = None, **kwargs) -> MemberCredit:
        defaults = {
            "member": self.member,
            "due_date": self.due_date,
            "amount": Decimal("10.00"),
            "purpose": "old purpose",
            "comment": "old comment",
        }
        defaults.update(kwargs)
        credit = MemberCredit.objects.create(**defaults)
        if payout_status is not None:
            credit.payout_payment = PaymentFactory.create(
                mandate_ref__member=self.member,
                amount=Decimal("-10.00"),
                due_date=self.due_date,
                status=payout_status,
                transaction=None,
                type=PAYMENT_TYPE_CREDIT_PAYOUT,
            )
            credit.save(update_fields=["payout_payment", "updated_at"])
        return credit

    def update_data(self, credit: MemberCredit) -> dict:
        return {
            "credit_id": credit.id,
            "due_date": (self.due_date + datetime.timedelta(days=10)).isoformat(),
            "amount": 42.5,
            "purpose": "new purpose",
            "comment": "new comment",
        }

    def test_update_asMember_returns403(self):
        credit = self.build_credit()
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.post(
            reverse("payments:member_credit_update"), data=self.update_data(credit)
        )

        self.assertStatusCode(response, 403)

    def test_update_creditWithOpenPayout_changesTheCreditAndThePayout(self):
        credit = self.build_credit(payout_status=Payment.PaymentStatus.OPEN)
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("payments:member_credit_update"), data=self.update_data(credit)
        )

        self.assertStatusCode(response, 200)
        credit.refresh_from_db()
        self.assertEqual(self.due_date + datetime.timedelta(days=10), credit.due_date)
        self.assertEqual(Decimal("42.50"), credit.amount)
        self.assertEqual("new purpose", credit.purpose)
        self.assertEqual("new comment", credit.comment)
        payout = credit.payout_payment
        self.assertEqual(Decimal("-42.50"), payout.amount)
        self.assertEqual(credit.due_date, payout.due_date)

    def test_update_dueDateInThePast_returns400(self):
        credit = self.build_credit(payout_status=Payment.PaymentStatus.OPEN)
        data = self.update_data(credit)
        data["due_date"] = (
            get_today(cache={}) - datetime.timedelta(days=1)
        ).isoformat()
        self.client.force_login(self.admin)

        response = self.client.post(reverse("payments:member_credit_update"), data=data)

        self.assertStatusCode(response, 400)
        credit.refresh_from_db()
        self.assertEqual(Decimal("10.00"), credit.amount)

    def test_update_exportedCredit_returns400AndKeepsTheCredit(self):
        credit = self.build_credit(payout_status=Payment.PaymentStatus.EXPORTED)
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("payments:member_credit_update"), data=self.update_data(credit)
        )

        self.assertStatusCode(response, 400)
        credit.refresh_from_db()
        self.assertEqual(Decimal("10.00"), credit.amount)
        self.assertEqual("old purpose", credit.purpose)

    def test_delete_asMember_returns403(self):
        credit = self.build_credit()
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.post(
            reverse("payments:member_credit_delete"), data={"credit_id": credit.id}
        )

        self.assertStatusCode(response, 403)

    def test_delete_creditWithOpenPayout_removesItAndThePayout(self):
        credit = self.build_credit(payout_status=Payment.PaymentStatus.OPEN)
        payout_id = credit.payout_payment_id
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("payments:member_credit_delete"), data={"credit_id": credit.id}
        )

        self.assertStatusCode(response, 200)
        self.assertFalse(MemberCredit.objects.filter(id=credit.id).exists())
        self.assertFalse(Payment.objects.filter(id=payout_id).exists())

    def test_delete_exportedCredit_returns400AndKeepsTheCredit(self):
        credit = self.build_credit(payout_status=Payment.PaymentStatus.EXPORTED)
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("payments:member_credit_delete"), data={"credit_id": credit.id}
        )

        self.assertStatusCode(response, 400)
        self.assertTrue(MemberCredit.objects.filter(id=credit.id).exists())
