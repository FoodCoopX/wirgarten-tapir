import datetime

from tapir.associations.models import AssociationDepositTransaction
from tapir.associations.tests.views.member_association_deposit_view.base import (
    MemberAssociationDepositViewTestCase,
)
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
        self._set_parameter(ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, False)
        self.assertStatusCode(self.client.get(self.url), 403)

    def test_get_otherMember_returns403(self):
        self.client.force_login(MemberFactory.create())
        self.assertStatusCode(self.client.get(self.url), 403)

    def test_get_memberIncreaseDisabled_hidesIncreaseOption(self):
        self._set_parameter(
            ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_MEMBER_INCREASE, False
        )
        self.assertFalse(self.client.get(self.url).json()["can_increase"])

    def test_get_adminAndMemberIncreaseDisabled_allowsIncrease(self):
        self._set_parameter(
            ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_MEMBER_INCREASE, False
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))
        self.assertTrue(self.client.get(self.url).json()["can_increase"])
