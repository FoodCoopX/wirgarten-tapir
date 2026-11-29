import datetime

from tapir.associations.models import AssociationDepositTransaction
from tapir.associations.tests.views.member_association_deposit_view.base import (
    MemberAssociationDepositViewTestCase,
)
from tapir.wirgarten.models import Payment
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory


class TestMemberAssociationDepositViewGet(MemberAssociationDepositViewTestCase):
    def test_get_default_returnsMembersTotalAndIncreaseOption(self):
        for member, amount in ((self.member, 50), (MemberFactory.create(), 900)):
            AssociationDepositTransaction.objects.create(
                member=member,
                transaction_type=AssociationDepositTransaction.Type.IMPORT,
                amount=amount,
                valid_at=self.membership.start_date,
            )
        response = self.client.get(self.url)
        self.assertStatusCode(response, 200)
        self.assertEqual(250, response.json()["amount"])
        self.assertTrue(response.json()["can_increase"])

    def test_get_individualAgreement_returnsPendingRequest(self):
        self.membership.deposit_agreement_requested_at = datetime.datetime(
            2026, 11, 1, tzinfo=datetime.UTC
        )
        self.membership.save(update_fields=["deposit_agreement_requested_at"])

        response = self.client.get(self.url)

        self.assertTrue(response.json()["agreement_requested"])

    def test_get_disabledFeature_returns403(self):
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=False)
        self.assertStatusCode(self.client.get(self.url), 403)

    def test_get_otherMember_returns403(self):
        self.client.force_login(MemberFactory.create())
        self.assertStatusCode(self.client.get(self.url), 403)

    def test_get_memberIncreaseDisabled_hidesIncreaseOption(self):
        self._set_parameter(
            key=ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_MEMBER_INCREASE, value=False
        )
        self.assertFalse(self.client.get(self.url).json()["can_increase"])

    def test_get_adminAndMemberIncreaseDisabled_allowsIncrease(self):
        self._set_parameter(
            key=ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_MEMBER_INCREASE, value=False
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))
        self.assertTrue(self.client.get(self.url).json()["can_increase"])

    def test_get_missingConsent_hidesIncreaseOption(self):
        self.member.sepa_consent = None
        self.member.save(update_fields=["sepa_consent"])

        self.assertFalse(self.client.get(self.url).json()["can_increase"])

    def test_get_futureConsent_hidesIncreaseOption(self):
        self.member.sepa_consent = datetime.datetime(2026, 11, 6, tzinfo=datetime.UTC)
        self.member.save(update_fields=["sepa_consent"])

        self.assertFalse(self.client.get(self.url).json()["can_increase"])

    def test_get_adminPendingFirstAgreement_showsAgreementOption(self):
        Payment.objects.filter(
            association_deposit_transaction__member=self.member
        ).delete()
        AssociationDepositTransaction.objects.filter(member=self.member).delete()
        self.membership.deposit_agreement_requested_at = datetime.datetime(
            2026, 11, 1, tzinfo=datetime.UTC
        )
        self.membership.save(update_fields=["deposit_agreement_requested_at"])
        self.client.force_login(MemberFactory.create(is_superuser=True))

        self.assertTrue(self.client.get(self.url).json()["can_increase"])

    def test_get_adminWithUnpaidImport_offersExplicitCollection(self):
        AssociationDepositTransaction.objects.create(
            member=self.member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT_OUTSTANDING,
            amount=50,
            valid_at=self.membership.start_date,
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(self.url)

        self.assertEqual(50, response.json()["collectable_amount"])
        self.assertTrue(response.json()["can_collect"])

    def test_get_memberWithUnpaidImport_showsAmountWithoutCollectionPermission(self):
        AssociationDepositTransaction.objects.create(
            member=self.member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT_OUTSTANDING,
            amount=50,
            valid_at=self.membership.start_date,
        )

        response = self.client.get(self.url)

        self.assertEqual(50, response.json()["collectable_amount"])
        self.assertFalse(response.json()["can_collect"])

    def test_get_endedMembership_allowsExistingDebtCollectionButNoIncrease(self):
        self.membership.end_date = datetime.date(2026, 10, 31)
        self.membership.save(update_fields=["end_date"])
        AssociationDepositTransaction.objects.create(
            member=self.member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT_OUTSTANDING,
            amount=50,
            valid_at=self.membership.start_date,
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(self.url)

        self.assertTrue(response.json()["can_collect"])
        self.assertFalse(response.json()["can_increase"])
