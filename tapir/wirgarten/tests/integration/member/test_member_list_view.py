import datetime
from decimal import Decimal

from django.urls import reverse
from rest_framework import status

from tapir.associations.models import AssociationDepositTransaction
from tapir.associations.tests.factories import (
    AssociationMembershipFactory,
    AssociationMembershipTypeFactory,
)
from tapir.core.config import LEGAL_STATUS_ASSOCIATION, LEGAL_STATUS_COOPERATIVE
from tapir.solidarity_contribution.tests.factories import SolidarityContributionFactory
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    CoopShareTransactionFactory,
    GrowingPeriodFactory,
    MemberFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestMemberListView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_memberListView_sortByLastNameAscending_compoundLowercaseLastNameSortedByFirstWord(
        self,
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        member_ids = {
            MemberFactory.create(last_name="Vogel").id,
            MemberFactory.create(last_name="von Adler").id,
            MemberFactory.create(last_name="Voss").id,
            MemberFactory.create(last_name="Ahlers").id,
        }

        response = self.client.get(
            reverse("wirgarten:member_list"), {"o": "last_name_sort_key"}
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        last_names = [
            member.last_name
            for member in response.context["object_list"]
            if member.id in member_ids
        ]

        self.assertEqual(
            ["Ahlers", "Vogel", "von Adler", "Voss"],
            last_names,
        )

    def test_memberListView_sortByLastNameAscending_umlautLastNameSortedAsIfSpelledOut(
        self,
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        member_ids = {
            MemberFactory.create(last_name="Häuser").id,
            MemberFactory.create(last_name="Heyne").id,
        }

        response = self.client.get(
            reverse("wirgarten:member_list"), {"o": "last_name_sort_key"}
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        last_names = [
            member.last_name
            for member in response.context["object_list"]
            if member.id in member_ids
        ]

        self.assertEqual(
            ["Häuser", "Heyne"],
            last_names,
        )

    def test_memberListView_sortBySolidarityContributionAscending_sortedByCurrentContributionAmount(
        self,
    ):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        now = mock_timezone(self, datetime.datetime(year=2026, month=6, day=15))
        today = now.date()

        member_low = MemberFactory.create(last_name="Low")
        member_high = MemberFactory.create(last_name="High")
        member_none = MemberFactory.create(last_name="None")
        SolidarityContributionFactory.create(
            member=member_low,
            amount=5,
            start_date=today - datetime.timedelta(days=1),
        )
        SolidarityContributionFactory.create(
            member=member_high,
            amount=25,
            start_date=today - datetime.timedelta(days=1),
        )
        member_ids = {member_low.id, member_high.id, member_none.id}

        response = self.client.get(
            reverse("wirgarten:member_list"), {"o": "current_member_contribution"}
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        last_names = [
            member.last_name
            for member in response.context["object_list"]
            if member.id in member_ids
        ]

        self.assertEqual(
            ["Low", "High", "None"],
            last_names,
        )

    def test_memberListView_automaticRenewalEnabled_contractStatusFilterHidden(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, value=True
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("wirgarten:member_list"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertNotIn("contract_status", response.context["filter"].form.fields)

    def test_memberListView_automaticRenewalDisabled_contractStatusFilterShown(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, value=False
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("wirgarten:member_list"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertIn("contract_status", response.context["filter"].form.fields)

    def test_get_depositEnabled_showsAgreedReceivedAndPendingAgreement(self):
        self._set_parameter(
            ParameterKeys.ORGANISATION_LEGAL_STATUS, LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, True)
        self.client.force_login(MemberFactory.create(is_superuser=True))
        membership = AssociationMembershipFactory.create(
            deposit_agreement_requested_at=datetime.datetime(
                2026, 11, 5, tzinfo=datetime.UTC
            )
        )
        AssociationDepositTransaction.objects.create(
            member=membership.member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT,
            amount=Decimal("125"),
            valid_at=datetime.date(2026, 11, 5),
        )
        AssociationDepositTransaction.objects.create(
            member=membership.member,
            transaction_type=AssociationDepositTransaction.Type.SUBSCRIPTION,
            amount=Decimal("75"),
            valid_at=datetime.date(2026, 11, 5),
        )

        response = self.client.get(reverse("wirgarten:member_list"))

        self.assertContains(response, "200,00")
        self.assertContains(response, "125,00")
        self.assertContains(response, "Individuelle Vereinbarung angefragt")

    def test_get_outstandingDeposits_usesAgreedAmountsRatherThanCurrentMinimum(self):
        self.client.force_login(MemberFactory.create(is_superuser=True))
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_MINIMUM, value=300)
        paid_individual = MemberFactory.create()
        outstanding = MemberFactory.create()
        paid_regular = MemberFactory.create()
        for member, kind, amount in (
            (paid_individual, AssociationDepositTransaction.Type.IMPORT, 100),
            (outstanding, AssociationDepositTransaction.Type.IMPORT, 200),
            (outstanding, AssociationDepositTransaction.Type.IMPORT_OUTSTANDING, 50),
            (paid_regular, AssociationDepositTransaction.Type.IMPORT, 250),
        ):
            AssociationDepositTransaction.objects.create(
                member=member,
                transaction_type=kind,
                amount=amount,
                valid_at=datetime.date(2026, 3, 1),
            )

        response = self.client.get(
            reverse("wirgarten:member_list"), {"deposit_status": "outstanding"}
        )

        self.assertStatusCode(response, 200)
        self.assertQuerySetEqual(response.context["object_list"], [outstanding])

    def test_get_emailVerifiedFilter_returnsMembersMatchingTheirKeycloakVerificationStatus(
        self,
    ):
        admin = MemberFactory.create(is_superuser=True, keycloak_id="admin")
        self.client.force_login(admin)
        verified = MemberFactory.create(keycloak_id="verified")
        unverified = MemberFactory.create(keycloak_id="unverified")
        without_account = MemberFactory.create(keycloak_id=None)
        self.mock_keycloak_client.get_users.return_value = [
            {"id": "admin", "emailVerified": True},
            {"id": "verified", "emailVerified": True},
            {"id": "unverified", "emailVerified": False},
        ]

        verified_response = self.client.get(
            reverse("wirgarten:member_list"), {"email_verified": True}
        )
        unverified_response = self.client.get(
            reverse("wirgarten:member_list"), {"email_verified": False}
        )

        self.assertStatusCode(verified_response, status.HTTP_200_OK)
        self.assertCountEqual(
            [admin, verified], verified_response.context["object_list"]
        )
        self.assertCountEqual(
            [unverified, without_account], unverified_response.context["object_list"]
        )

    def test_get_cooperativeSupportingMemberFilter_returnsShareholdersWithoutActiveOrFutureSubscription(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COOPERATIVE
        )
        mock_timezone(self, datetime.datetime(year=2026, month=6, day=15))
        self.client.force_login(MemberFactory.create(is_superuser=True))
        supporting_member = MemberFactory.create()
        member_with_subscription = MemberFactory.create()
        member_with_past_subscription = MemberFactory.create()
        member_with_future_subscription = MemberFactory.create()
        for member in (
            supporting_member,
            member_with_subscription,
            member_with_past_subscription,
            member_with_future_subscription,
        ):
            CoopShareTransactionFactory.create(
                member=member, valid_at=datetime.date(year=2026, month=1, day=1)
            )
        SubscriptionFactory.create(
            member=member_with_subscription,
            period=GrowingPeriodFactory.create(
                start_date=datetime.date(year=2026, month=1, day=1),
                end_date=datetime.date(year=2026, month=12, day=31),
            ),
        )
        SubscriptionFactory.create(
            member=member_with_past_subscription,
            period=GrowingPeriodFactory.create(
                start_date=datetime.date(year=2025, month=1, day=1),
                end_date=datetime.date(year=2025, month=12, day=31),
            ),
        )
        SubscriptionFactory.create(
            member=member_with_future_subscription,
            period=GrowingPeriodFactory.create(
                start_date=datetime.date(year=2027, month=1, day=1),
                end_date=datetime.date(year=2027, month=12, day=31),
            ),
        )
        MemberFactory.create()

        response = self.client.get(
            reverse("wirgarten:member_list"), {"membership_type": "foerdermitglied"}
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertCountEqual(
            [supporting_member, member_with_past_subscription],
            response.context["object_list"],
        )

    def test_get_associationWithoutSupportingTypeAndSupportingMemberFilter_returnsMembersWithoutActiveOrFutureSubscription(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        mock_timezone(self, datetime.datetime(year=2026, month=6, day=15))
        self.client.force_login(MemberFactory.create(is_superuser=True))
        supporting_membership = AssociationMembershipFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1)
        )
        membership_with_subscription = AssociationMembershipFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1)
        )
        SubscriptionFactory.create(
            member=membership_with_subscription.member,
            period=GrowingPeriodFactory.create(
                start_date=datetime.date(year=2026, month=1, day=1),
                end_date=datetime.date(year=2026, month=12, day=31),
            ),
        )
        membership_with_future_subscription = AssociationMembershipFactory.create(
            start_date=datetime.date(year=2026, month=1, day=1)
        )
        SubscriptionFactory.create(
            member=membership_with_future_subscription.member,
            period=GrowingPeriodFactory.create(
                start_date=datetime.date(year=2027, month=1, day=1),
                end_date=datetime.date(year=2027, month=12, day=31),
            ),
        )
        MemberFactory.create()

        response = self.client.get(
            reverse("wirgarten:member_list"), {"membership_type": "foerdermitglied"}
        )

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertQuerySetEqual(
            response.context["object_list"], [supporting_membership.member]
        )

    def test_get_associationWithSupportingType_supportingMemberChoiceNotOffered(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        supporting_type = AssociationMembershipTypeFactory.create(
            is_supporting_membership=True
        )
        self.client.force_login(MemberFactory.create(is_superuser=True))

        response = self.client.get(reverse("wirgarten:member_list"))

        self.assertStatusCode(response, status.HTTP_200_OK)
        choices = dict(
            response.context["filter"].form.fields["membership_type"].choices
        )
        self.assertIn(supporting_type.id, choices)
        self.assertNotIn("foerdermitglied", choices)
