import datetime

from django.urls import reverse

from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.core.config import (
    LEGAL_STATUS_ASSOCIATION,
    LEGAL_STATUS_COMPANY,
    LEGAL_STATUS_COOPERATIVE,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    CoopShareTransactionFactory,
    GrowingPeriodFactory,
    MemberFactory,
    ProductPriceFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestMemberDetailViewTrialPeriodNotice(TapirIntegrationTest):
    NOTICE_PERIOD_TEXT = "danach gilt die reguläre Kündigungsfrist"
    COOP_TEXT = "Deine Beitrittserklärung zur Genossenschaft"

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, datetime.datetime(year=2026, month=12, day=22))
        self._set_parameter(ParameterKeys.TRIAL_PERIOD_ENABLED, True)
        self._set_parameter(ParameterKeys.TRIAL_PERIOD_DURATION, 4)
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

    def _get_page_of_member_with_contract(
        self, contract_start_date: datetime.date, member=None
    ):
        member = member or MemberFactory.create()
        growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=6, day=29),
            end_date=datetime.date(year=2027, month=6, day=27),
        )
        price = ProductPriceFactory.create(
            product__name="M-Anteil", valid_from=growing_period.start_date
        )
        SubscriptionFactory.create(
            member=member,
            period=growing_period,
            product=price.product,
            start_date=contract_start_date,
            quantity=1,
        )
        return self._get_page(member)

    def _get_page_of_member_with_future_coop_entry(self):
        member = MemberFactory.create()
        CoopShareTransactionFactory.create(
            member=member, valid_at=datetime.date(year=2027, month=2, day=15)
        )
        return self._get_page(member)

    def _get_page(self, member):
        self.client.force_login(member)
        response = self.client.get(reverse("wirgarten:member_detail", args=[member.id]))
        self.assertStatusCode(response, 200)
        return response

    def test_get_contractInTrialWithAutomaticRenewal_showsNoticeWithNoticePeriod(self):
        self._set_parameter(ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, True)

        response = self._get_page_of_member_with_contract(
            datetime.date(year=2026, month=12, day=14)
        )

        self.assertContains(
            response,
            "<li>1 × M-Anteil: bis zum <strong>10.01.2027</strong></li>",
            html=True,
        )
        self.assertContains(response, self.NOTICE_PERIOD_TEXT)

    def test_get_contractInTrialWithoutAutomaticRenewal_showsNoticeWithoutNoticePeriod(
        self,
    ):
        self._set_parameter(ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, False)

        response = self._get_page_of_member_with_contract(
            datetime.date(year=2026, month=12, day=14)
        )

        self.assertContains(
            response,
            "<li>1 × M-Anteil: bis zum <strong>10.01.2027</strong></li>",
            html=True,
        )
        self.assertNotContains(response, self.NOTICE_PERIOD_TEXT)

    def test_get_trialOver_showsNoNotice(self):
        self._set_parameter(ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, True)

        response = self._get_page_of_member_with_contract(
            datetime.date(year=2026, month=11, day=23)
        )

        self.assertNotContains(response, "Deine Probezeit läuft noch für")
        self.assertNotContains(response, self.COOP_TEXT)

    def test_get_coopEntryInTheFuture_showsWithdrawalDateWithoutTrialPeriod(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_COOPERATIVE
        )

        response = self._get_page_of_member_with_future_coop_entry()

        self.assertContains(response, self.COOP_TEXT)
        self.assertContains(response, "<strong>14.02.2027</strong> zurückziehen.")
        self.assertNotContains(response, "Deine Probezeit läuft noch für")

    def test_get_coopEntryInTheFutureAndContract_showsThatContractsMustBeCancelledToo(
        self,
    ):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_COOPERATIVE
        )
        member = MemberFactory.create()
        CoopShareTransactionFactory.create(
            member=member, valid_at=datetime.date(year=2027, month=2, day=15)
        )

        response = self._get_page_of_member_with_contract(
            datetime.date(year=2026, month=12, day=14), member=member
        )

        self.assertContains(
            response,
            "<strong>14.02.2027</strong> zurückziehen, wenn du auch alle Verträge kündigst.",
        )

    def _get_page_of_member_with_future_coop_and_association_entry(self):
        member = MemberFactory.create()
        CoopShareTransactionFactory.create(
            member=member, valid_at=datetime.date(year=2027, month=2, day=15)
        )
        AssociationMembershipFactory.create(
            member=member, start_date=datetime.date(year=2027, month=3, day=1)
        )
        return self._get_page(member)

    def test_get_organisationIsAssociation_showsWithdrawalDateOfAssociation(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )

        response = self._get_page_of_member_with_future_coop_and_association_entry()

        self.assertContains(response, "Deine Beitrittserklärung zum Verein")
        self.assertContains(response, "<strong>28.02.2027</strong> zurückziehen.")
        self.assertNotContains(response, self.COOP_TEXT)

    def test_get_organisationIsCompany_showsNoWithdrawalDate(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_COMPANY
        )

        response = self._get_page_of_member_with_future_coop_and_association_entry()

        self.assertNotContains(response, "Deine Beitrittserklärung")
