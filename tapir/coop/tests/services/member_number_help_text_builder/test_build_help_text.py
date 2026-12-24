import datetime

from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.coop.services.member_number_help_text_builder import (
    MemberNumberHelpTextBuilder,
)
from tapir.core.config import (
    LEGAL_STATUS_ASSOCIATION,
    LEGAL_STATUS_COMPANY,
    LEGAL_STATUS_COOPERATIVE,
)
from tapir.wirgarten.models import Member
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    CoopShareTransactionFactory,
    GrowingPeriodFactory,
    MemberFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestBuildHelpText(TapirIntegrationTest):
    TODAY = datetime.date(year=2027, month=3, day=10)
    TOMORROW = datetime.date(year=2027, month=3, day=11)
    YESTERDAY = datetime.date(year=2027, month=3, day=9)
    CONFIGURATION_HINT = " Das steuerst du in der Konfiguration mit „Mitgliedsnummer erst nach Ablauf der Probezeit vergeben“."

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(
            self,
            datetime.datetime.combine(self.TODAY, datetime.time(hour=12)),
        )
        self._set_parameter(key=ParameterKeys.TRIAL_PERIOD_ENABLED, value=True)
        self._set_parameter(
            key=ParameterKeys.MEMBER_NUMBER_ONLY_AFTER_TRIAL, value=True
        )

    def _build(self, member: Member, is_admin: bool = False) -> str | None:
        return MemberNumberHelpTextBuilder.build_help_text(
            member=member, reference_date=self.TODAY, is_admin=is_admin, cache={}
        )

    def test_buildHelpText_cooperativeAndMemberNotJoinedYet_returnsTextAboutJoining(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COOPERATIVE
        )
        member = MemberFactory.create(member_no=12)
        CoopShareTransactionFactory.create(member=member, valid_at=self.TOMORROW)

        self.assertEqual(
            "Deine Mitgliedsnummer siehst du hier, sobald du Mitglied der Genossenschaft bist.",
            self._build(member),
        )
        self.assertEqual(
            "Die Mitgliedsnummer erscheint hier, sobald das Mitglied der Genossenschaft beigetreten ist."
            + self.CONFIGURATION_HINT,
            self._build(member, is_admin=True),
        )

    def test_buildHelpText_cooperativeAndMemberHasJoined_returnsNone(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COOPERATIVE
        )
        member = MemberFactory.create(member_no=12)
        CoopShareTransactionFactory.create(member=member, valid_at=self.YESTERDAY)

        self.assertIsNone(self._build(member))

    def test_buildHelpText_associationMembershipNotStartedYet_returnsTextAboutStart(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(
            key=ParameterKeys.ASSOCIATIONS_ENABLE_ASSOCIATION_MEMBERSHIPS, value=True
        )
        member = MemberFactory.create(member_no=12)
        AssociationMembershipFactory.create(member=member, start_date=self.TOMORROW)

        self.assertEqual(
            "Deine Mitgliedsnummer siehst du hier, sobald deine Mitgliedschaft im Verein begonnen hat.",
            self._build(member),
        )
        self.assertEqual(
            "Die Mitgliedsnummer erscheint hier, sobald die Mitgliedschaft im Verein begonnen hat."
            + self.CONFIGURATION_HINT,
            self._build(member, is_admin=True),
        )

    def test_buildHelpText_associationWithoutMemberships_returnsNone(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(
            key=ParameterKeys.ASSOCIATIONS_ENABLE_ASSOCIATION_MEMBERSHIPS, value=False
        )

        self.assertIsNone(self._build(MemberFactory.create(member_no=12)))

    def test_buildHelpText_companyAndMemberInTrial_returnsTextAboutTrial(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COMPANY
        )
        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=1, day=1),
            end_date=datetime.date(year=2027, month=12, day=31),
        )
        member = MemberFactory.create(member_no=12)
        SubscriptionFactory.create(
            member=member,
            period=growing_period,
            start_date=datetime.date(year=2027, month=3, day=8),
            end_date=growing_period.end_date,
        )

        self.assertEqual(
            "Deine Mitgliedsnummer siehst du hier, sobald deine Probezeit vorbei ist.",
            self._build(member),
        )
        self.assertEqual(
            "Die Mitgliedsnummer erscheint hier, sobald die Probezeit des Mitglieds vorbei ist."
            + self.CONFIGURATION_HINT,
            self._build(member, is_admin=True),
        )

    def test_buildHelpText_numberAssignedImmediately_returnsNone(self):
        self._set_parameter(
            key=ParameterKeys.MEMBER_NUMBER_ONLY_AFTER_TRIAL, value=False
        )

        self.assertIsNone(self._build(MemberFactory.create(member_no=None)))

    def test_buildHelpText_trialPeriodDisabled_adminTextDoesntMentionConfiguration(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COOPERATIVE
        )
        self._set_parameter(key=ParameterKeys.TRIAL_PERIOD_ENABLED, value=False)

        self.assertEqual(
            "Die Mitgliedsnummer erscheint hier, sobald das Mitglied der Genossenschaft beigetreten ist.",
            self._build(MemberFactory.create(member_no=12), is_admin=True),
        )
