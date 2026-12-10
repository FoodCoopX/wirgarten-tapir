import datetime

from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.coop.services.token_builder_coop_entry import TokenBuilderCoopEntry
from tapir.core.config import LEGAL_STATUS_COOPERATIVE, LEGAL_STATUS_ASSOCIATION
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import CoopShareTransactionFactory, MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestBuildMembershipStartDate(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        mock_timezone(test=self, now=datetime.datetime(year=2025, month=6, day=15))

    def test_buildMembershipStartDate_coopEntryDateInThePast_returnsAlreadyMemberSentence(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COOPERATIVE
        )
        member = MemberFactory.create()
        CoopShareTransactionFactory.create(
            member=member, valid_at=datetime.date(year=2023, month=3, day=1)
        )
        CoopShareTransactionFactory.create(
            member=member, valid_at=datetime.date(year=2025, month=7, day=1)
        )

        result = TokenBuilderCoopEntry.build_membership_start_date(
            member=member, cache={}
        )

        self.assertEqual("Du bist bereits seit dem 01.03.2023 Mitglied", result)

    def test_buildMembershipStartDate_coopEntryDateInTheFuture_returnsDate(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COOPERATIVE
        )
        member = MemberFactory.create()
        CoopShareTransactionFactory.create(
            member=member, valid_at=datetime.date(year=2025, month=7, day=1)
        )

        result = TokenBuilderCoopEntry.build_membership_start_date(
            member=member, cache={}
        )

        self.assertEqual("01.07.2025", result)

    def test_buildMembershipStartDate_associationEntryDateIsToday_returnsDate(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member, start_date=datetime.date(year=2025, month=6, day=15)
        )

        result = TokenBuilderCoopEntry.build_membership_start_date(
            member=member, cache={}
        )

        self.assertEqual("15.06.2025", result)

    def test_buildMembershipStartDate_associationEntryDateInThePast_returnsAlreadyMemberSentence(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member, start_date=datetime.date(year=2024, month=1, day=1)
        )

        result = TokenBuilderCoopEntry.build_membership_start_date(
            member=member, cache={}
        )

        self.assertEqual("Du bist bereits seit dem 01.01.2024 Mitglied", result)

    def test_buildMembershipStartDate_noMembership_returnsNoDate(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COOPERATIVE
        )
        member = MemberFactory.create()

        result = TokenBuilderCoopEntry.build_membership_start_date(
            member=member, cache={}
        )

        self.assertEqual("Kein Datum", result)
