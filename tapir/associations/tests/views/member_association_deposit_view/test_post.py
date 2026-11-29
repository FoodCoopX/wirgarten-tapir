import datetime
from decimal import Decimal

from tapir.associations.models import (
    AssociationDepositTransaction,
    AssociationDepositAgreedLogEntry,
    AssociationMembershipUpdatedLogEntry,
)
from tapir.associations.tests.views.member_association_deposit_view.base import (
    MemberAssociationDepositViewTestCase,
)
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory


class TestMemberAssociationDepositViewPost(MemberAssociationDepositViewTestCase):
    def _post_increase(self, **values: str | bool):
        return self.client.post(
            self.url,
            {"total_amount": "250", "confirmation": True, **values},
            content_type="application/json",
        )

    def test_post_default_createsOnlyDifference(self):
        self.assertStatusCode(self._post_increase(), 200)
        self.assertCountEqual(
            [Decimal("200"), Decimal("50")],
            AssociationDepositTransaction.objects.filter(
                member=self.member
            ).values_list("amount", flat=True),
        )

    def test_post_repeatedTotal_rejectsWithoutNewPayment(self):
        self.assertStatusCode(self._post_increase(), 200)
        self.assertStatusCode(self._post_increase(), 400)
        self.assertEqual(2, AssociationDepositTransaction.objects.count())

    def test_post_missingConfirmation_createsNoTransaction(self):
        self.assertStatusCode(self._post_increase(confirmation=False), 400)
        self.assertEqual(1, AssociationDepositTransaction.objects.count())

    def test_post_disabledFeature_returns403(self):
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=False)
        self.assertStatusCode(self._post_increase(), 403)
        self.assertEqual(1, AssociationDepositTransaction.objects.count())

    def test_post_memberIncreaseDisabled_returns403(self):
        self._set_parameter(
            key=ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_MEMBER_INCREASE, value=False
        )
        self.assertStatusCode(self._post_increase(), 403)

    def test_post_otherMember_returns403(self):
        self.client.force_login(MemberFactory.create())
        self.assertStatusCode(self._post_increase(), 403)

    def test_post_adminAndMemberIncreaseDisabled_createsAttributedIncrease(self):
        admin = MemberFactory.create(is_superuser=True)
        self.client.force_login(admin)
        self._set_parameter(
            key=ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_MEMBER_INCREASE, value=False
        )
        self.assertStatusCode(self._post_increase(), 200)
        entry = AssociationDepositAgreedLogEntry.objects.get(amount=50)
        self.assertEqual(admin.pk, entry.actor_id)
        self.assertEqual(self.member.pk, entry.user_id)

    def test_post_adminFirstAgreement_createsNegotiatedPaymentAndClearsRequest(self):
        Payment.objects.filter(
            association_deposit_transaction__member=self.member
        ).delete()
        AssociationDepositTransaction.objects.filter(member=self.member).delete()
        self.membership.deposit_agreement_requested_at = datetime.datetime(
            2026, 11, 1, tzinfo=datetime.UTC
        )
        self.membership.save(update_fields=["deposit_agreement_requested_at"])
        admin = MemberFactory.create(is_superuser=True)
        self.client.force_login(admin)

        response = self._post_increase(total_amount="100")

        self.assertStatusCode(response, 200)
        deposit = AssociationDepositTransaction.objects.get(member=self.member)
        self.assertEqual(Decimal("100"), deposit.amount)
        self.assertEqual(Decimal("100"), deposit.payments.get().amount)
        self.membership.refresh_from_db()
        self.assertIsNone(self.membership.deposit_agreement_requested_at)
        log = AssociationMembershipUpdatedLogEntry.objects.get(user=self.member)
        self.assertEqual(admin.pk, log.actor_id)
        self.assertStatusCode(self._post_increase(total_amount="100"), 400)
        self.assertEqual(
            1,
            Payment.objects.filter(
                association_deposit_transaction__member=self.member
            ).count(),
        )

    def test_post_memberCannotResolveOwnFirstAgreement_keepsRequest(self):
        Payment.objects.filter(
            association_deposit_transaction__member=self.member
        ).delete()
        AssociationDepositTransaction.objects.filter(member=self.member).delete()
        self.membership.deposit_agreement_requested_at = datetime.datetime(
            2026, 11, 1, tzinfo=datetime.UTC
        )
        self.membership.save(update_fields=["deposit_agreement_requested_at"])

        self.assertStatusCode(self._post_increase(total_amount="100"), 400)
        self.assertFalse(AssociationDepositTransaction.objects.exists())
        self.membership.refresh_from_db()
        self.assertIsNotNone(self.membership.deposit_agreement_requested_at)

    def test_post_offStepIncrease_rejectsWithoutPayment(self):
        self.assertStatusCode(self._post_increase(total_amount="225"), 400)
        self.assertEqual(1, AssociationDepositTransaction.objects.count())

    def test_post_increaseWithUnpaidImport_collectsOnlyNewDifference(self):
        outstanding = AssociationDepositTransaction.objects.create(
            member=self.member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT_OUTSTANDING,
            amount=50,
            valid_at=self.membership.start_date,
        )

        self.assertStatusCode(self._post_increase(total_amount="300"), 200)
        self.assertFalse(outstanding.payments.exists())
        self.assertEqual(
            Decimal("50"),
            AssociationDepositTransaction.objects.get(
                member=self.member,
                amount=50,
                transaction_type=AssociationDepositTransaction.Type.SUBSCRIPTION,
            )
            .payments.get()
            .amount,
        )

    def test_post_sameTotalWithUnpaidImport_doesNotImplyCollection(self):
        outstanding = AssociationDepositTransaction.objects.create(
            member=self.member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT_OUTSTANDING,
            amount=50,
            valid_at=self.membership.start_date,
        )

        self.assertStatusCode(self._post_increase(total_amount="250"), 400)
        self.assertFalse(outstanding.payments.exists())
