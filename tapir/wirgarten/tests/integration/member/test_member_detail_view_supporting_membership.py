import datetime
from unittest.mock import Mock, patch

from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION, LEGAL_STATUS_COOPERATIVE
from tapir.subscriptions.services.contract_start_date_calculator import (
    ContractStartDateCalculator,
)
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.views.member.details.member_details import MemberDetailView


class TestMemberDetailViewSupportingMembership(TapirIntegrationTest):
    TODAY = datetime.date(year=2027, month=6, day=15)
    NEXT_CONTRACT_START_DATE = datetime.date(year=2027, month=6, day=22)

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )

    @classmethod
    def _build_context(cls, member_id: str) -> dict:
        view = MemberDetailView()
        view.object = Member.objects.get(id=member_id)
        context = {}
        view.add_supporting_membership_context(
            context=context, today=cls.TODAY, cache={}
        )
        return context

    @patch.object(
        ContractStartDateCalculator, "get_next_contract_start_date", autospec=True
    )
    def test_addSupportingMembershipContext_supportingWithoutFutureChange_setsWarningData(
        self, mock_get_next_contract_start_date: Mock
    ):
        mock_get_next_contract_start_date.return_value = self.NEXT_CONTRACT_START_DATE
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=True,
            start_date=self.TODAY - datetime.timedelta(days=1),
            end_date=None,
        )

        context = self._build_context(member.id)

        self.assertEqual(
            self.NEXT_CONTRACT_START_DATE, context["next_contract_start_date"]
        )
        self.assertTrue(context["is_supporting_member_at_next_contract_start"])
        self.assertIsNone(context["next_non_supporting_membership_start_date"])

    @patch.object(
        ContractStartDateCalculator, "get_next_contract_start_date", autospec=True
    )
    def test_addSupportingMembershipContext_supportingWithFutureChange_setsChangeDate(
        self, mock_get_next_contract_start_date: Mock
    ):
        mock_get_next_contract_start_date.return_value = self.NEXT_CONTRACT_START_DATE
        future_start_date = self.NEXT_CONTRACT_START_DATE + datetime.timedelta(days=10)
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=True,
            start_date=self.TODAY - datetime.timedelta(days=1),
            end_date=future_start_date - datetime.timedelta(days=1),
        )
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=False,
            start_date=future_start_date,
            end_date=None,
        )

        context = self._build_context(member.id)

        self.assertTrue(context["is_supporting_member_at_next_contract_start"])
        self.assertEqual(
            future_start_date, context["next_non_supporting_membership_start_date"]
        )

    @patch.object(
        ContractStartDateCalculator, "get_next_contract_start_date", autospec=True
    )
    def test_addSupportingMembershipContext_changeEffectiveAtNextStart_setsNoWarning(
        self, mock_get_next_contract_start_date: Mock
    ):
        mock_get_next_contract_start_date.return_value = self.NEXT_CONTRACT_START_DATE
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=True,
            start_date=self.TODAY - datetime.timedelta(days=1),
            end_date=self.NEXT_CONTRACT_START_DATE - datetime.timedelta(days=1),
        )
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=False,
            start_date=self.NEXT_CONTRACT_START_DATE,
            end_date=None,
        )

        context = self._build_context(member.id)

        self.assertFalse(context["is_supporting_member_at_next_contract_start"])
        self.assertIsNone(context["next_non_supporting_membership_start_date"])

    def test_addSupportingMembershipContext_notAssociation_setsNoWarningData(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_COOPERATIVE
        )
        member = MemberFactory.create()

        context = self._build_context(member.id)

        self.assertFalse(context["is_supporting_member_at_next_contract_start"])
        self.assertIsNone(context["next_non_supporting_membership_start_date"])
