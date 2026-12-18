import datetime
import json
from decimal import Decimal

from django.urls import reverse

from tapir.payments.config import PAYMENT_TYPE_CREDIT_PAYOUT
from tapir.payments.models import MemberCredit
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory, PaymentFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_today


class TestMemberCreditMarkPaidApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.admin = MemberFactory.create(is_superuser=True)
        self.member = MemberFactory.create()
        self.credit = MemberCredit.objects.create(
            member=self.member,
            due_date=get_today(cache={}) + datetime.timedelta(days=30),
            amount=Decimal("10.00"),
            purpose="test purpose",
            comment="test comment",
        )
        self.payout = PaymentFactory.create(
            mandate_ref__member=self.member,
            amount=Decimal("-10.00"),
            due_date=self.credit.due_date,
            status=Payment.PaymentStatus.EXPORTED,
            type=PAYMENT_TYPE_CREDIT_PAYOUT,
        )
        self.credit.payout_payment = self.payout
        self.credit.save(update_fields=["payout_payment", "updated_at"])

    def test_post_asMember_returns403(self):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self.client.post(
            reverse("payments:member_credit_mark_paid"),
            data=json.dumps({"credit_ids": [self.credit.id]}),
            content_type="application/json",
        )

        self.assertStatusCode(response, 403)

    def test_post_asAdmin_marksThePayoutAsPaid(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("payments:member_credit_mark_paid"),
            data=json.dumps({"credit_ids": [self.credit.id]}),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.payout.refresh_from_db()
        self.assertEqual(Payment.PaymentStatus.PAID, self.payout.status)
        self.assertEqual(get_today(cache={}), self.payout.paid_on)

    def test_post_alreadyPaid_returns400(self):
        self.payout.status = Payment.PaymentStatus.PAID
        self.payout.save(update_fields=["status", "updated_at"])
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("payments:member_credit_mark_paid"),
            data=json.dumps({"credit_ids": [self.credit.id]}),
            content_type="application/json",
        )

        self.assertStatusCode(response, 400)

    def test_post_creditWithoutPayout_returns400(self):
        credit = MemberCredit.objects.create(
            member=self.member,
            due_date=get_today(cache={}) + datetime.timedelta(days=30),
            amount=Decimal("5.00"),
            purpose="no payout",
            comment="",
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("payments:member_credit_mark_paid"),
            data=json.dumps({"credit_ids": [credit.id]}),
            content_type="application/json",
        )

        self.assertStatusCode(response, 400)
