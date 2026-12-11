import datetime
from decimal import Decimal

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework import status

from tapir.associations.models import AssociationDepositTransaction
from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.core.config import (
    LEGAL_STATUS_ASSOCIATION,
    LEGAL_STATUS_COMPANY,
    LEGAL_STATUS_COOPERATIVE,
)
from tapir.solidarity_contribution.tests.factories import SolidarityContributionFactory
from tapir.wirgarten.models import Member, PickupLocation
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    NOW,
    TODAY,
    CoopShareTransactionFactory,
    GrowingPeriodFactory,
    MemberFactory,
    MemberPickupLocationFactory,
    PickupLocationFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestMemberListApiView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, NOW)
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COOPERATIVE
        )

    def _get(self, **params: str | int | bool):
        return self.client.get(
            reverse("core:member_list"), {"limit": 20, "offset": 0, **params}
        )

    def _get_results(self, **params: str | int | bool) -> list[dict]:
        response = self._get(**params)
        self.assertStatusCode(response, status.HTTP_200_OK)
        return response.json()["results"]

    def _get_result_ids(self, **params: str | int | bool) -> list[str]:
        return [row["id"] for row in self._get_results(**params)]

    def _get_row(self, member: Member) -> dict:
        return next(row for row in self._get_results() if row["id"] == member.id)

    def _create_member_with_contract(self, pickup_location: PickupLocation) -> Member:
        member = MemberFactory.create()
        CoopShareTransactionFactory.create(member=member)
        MemberPickupLocationFactory.create(
            member=member, pickup_location=pickup_location
        )
        SubscriptionFactory.create(member=member, period=GrowingPeriodFactory.create())
        SolidarityContributionFactory.create(member=member, amount=5, start_date=TODAY)
        return member

    def test_get_loggedInAsNormalMember_returns403(self):
        self.client.force_login(MemberFactory.create())

        response = self._get()

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_default_returnsDisplayedDataOfTheMember(self):
        self._login_as_admin()
        member = MemberFactory.create(
            first_name="Erika",
            last_name="Mustermann",
            email="erika@example.com",
            phone_number="+4915112345678",
            member_no=42,
        )
        CoopShareTransactionFactory.create(member=member, quantity=3, share_price=50)
        MemberPickupLocationFactory.create(
            member=member, pickup_location=PickupLocationFactory.create(name="Hof")
        )
        SolidarityContributionFactory.create(
            member=member,
            amount=Decimal("7.5"),
            start_date=TODAY + datetime.timedelta(days=10),
        )
        self.mock_keycloak_client.get_user.return_value = {"emailVerified": True}

        row = self._get_row(member)

        self.assertEqual("Erika", row["first_name"])
        self.assertEqual("Mustermann", row["last_name"])
        self.assertEqual("erika@example.com", row["email"])
        self.assertTrue(row["email_verified"])
        self.assertEqual("+4915112345678", row["phone_number"])
        self.assertEqual(150, row["coop_shares_total_value"])
        self.assertIsNone(row["deposit_agreed"])
        self.assertEqual(0, row["monthly_payment"])
        self.assertIsNone(row["current_contribution"])
        self.assertEqual(7.5, row["future_contribution_amount"])
        self.assertEqual(
            (TODAY + datetime.timedelta(days=10)).isoformat(),
            row["future_contribution_start_date"],
        )
        self.assertEqual("Hof", row["pickup_location_name"])
        self.assertTrue(row["has_pickup_location_without_subscription"])
        self.assertIsNotNone(row["member_number"])
        self.assertIsNone(row["exit_date"])

    def test_get_memberHasPickupLocationAndContract_noPickupLocationWarning(self):
        self._login_as_admin()
        member = self._create_member_with_contract(
            pickup_location=PickupLocationFactory.create()
        )

        row = self._get_row(member)

        self.assertFalse(row["has_pickup_location_without_subscription"])

    def test_get_notCooperative_coopSharesNotReturned(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_COMPANY
        )
        self._login_as_admin()
        member = MemberFactory.create()
        CoopShareTransactionFactory.create(member=member)

        row = self._get_row(member)

        self.assertIsNone(row["coop_shares_total_value"])

    def test_get_moreMembersThanTheLimit_returnsTotalCountAndOnlyThePage(self):
        self._login_as_admin()
        for _ in range(4):
            MemberFactory.create()

        response = self._get(limit=2)

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertEqual(5, response.json()["count"])
        self.assertEqual(2, len(response.json()["results"]))

    def test_get_sortByLastNameAscending_compoundLowercaseLastNameSortedByFirstWord(
        self,
    ):
        self._login_as_admin()
        for last_name in ["Vogel", "von Adler", "Voss", "Ahlers"]:
            MemberFactory.create(last_name=last_name)

        rows = self._get_results(o="last_name_sort_key")

        self.assertEqual(
            ["Ahlers", "Vogel", "von Adler", "Voss"],
            [
                row["last_name"]
                for row in rows
                if row["last_name"] in ["Vogel", "von Adler", "Voss", "Ahlers"]
            ],
        )

    def test_get_sortByLastNameAscending_umlautLastNameSortedAsIfSpelledOut(self):
        self._login_as_admin()
        MemberFactory.create(last_name="Heyne")
        MemberFactory.create(last_name="Häuser")

        rows = self._get_results(o="last_name_sort_key")

        self.assertEqual(
            ["Häuser", "Heyne"],
            [
                row["last_name"]
                for row in rows
                if row["last_name"] in ["Häuser", "Heyne"]
            ],
        )

    def test_get_sortBySolidarityContributionAscending_sortedByCurrentContributionAmount(
        self,
    ):
        admin = self._login_as_admin()
        member_low = MemberFactory.create()
        member_high = MemberFactory.create()
        SolidarityContributionFactory.create(
            member=member_low, amount=5, start_date=TODAY
        )
        SolidarityContributionFactory.create(
            member=member_high, amount=25, start_date=TODAY
        )

        result_ids = self._get_result_ids(o="current_member_contribution")

        self.assertEqual([member_low.id, member_high.id, admin.id], result_ids)

    def test_get_unknownOrdering_returns400(self):
        self._login_as_admin()

        response = self._get(o="password")

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)

    def test_get_pickupLocationFilter_returnsMembersWithThatCurrentPickupLocation(
        self,
    ):
        self._login_as_admin()
        pickup_location = PickupLocationFactory.create()
        member = MemberFactory.create()
        MemberPickupLocationFactory.create(
            member=member, pickup_location=pickup_location
        )
        moved_away = MemberFactory.create()
        MemberPickupLocationFactory.create(
            member=moved_away, pickup_location=pickup_location
        )
        MemberPickupLocationFactory.create(
            member=moved_away, valid_from=TODAY - datetime.timedelta(days=1)
        )

        result_ids = self._get_result_ids(pickup_location=pickup_location.id)

        self.assertEqual([member.id], result_ids)

    def test_get_unknownPickupLocation_returns400(self):
        self._login_as_admin()

        response = self._get(pickup_location="unknown")

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)

    def test_get_searchFilter_returnsMatchingMembers(self):
        self._login_as_admin()
        member = MemberFactory.create(first_name="Ottilie")
        MemberFactory.create(first_name="Erika")

        result_ids = self._get_result_ids(search="ottil")

        self.assertEqual([member.id], result_ids)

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

        verified_ids = self._get_result_ids(email_verified=True)
        unverified_ids = self._get_result_ids(email_verified=False)

        self.assertCountEqual([admin.id, verified.id], verified_ids)
        self.assertCountEqual([unverified.id, without_account.id], unverified_ids)

    def test_get_depositEnabled_returnsAgreedReceivedAndPendingAgreement(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self._login_as_admin()
        membership = AssociationMembershipFactory.create(
            deposit_agreement_requested_at=NOW
        )
        AssociationDepositTransaction.objects.create(
            member=membership.member,
            transaction_type=AssociationDepositTransaction.Type.IMPORT,
            amount=Decimal("125"),
            valid_at=TODAY,
        )
        AssociationDepositTransaction.objects.create(
            member=membership.member,
            transaction_type=AssociationDepositTransaction.Type.SUBSCRIPTION,
            amount=Decimal("75"),
            valid_at=TODAY,
        )

        row = self._get_row(membership.member)

        self.assertEqual(200, row["deposit_agreed"])
        self.assertEqual(125, row["deposit_exported"])
        self.assertTrue(row["deposit_agreement_requested"])

    def test_get_outstandingDeposits_usesAgreedAmountsRatherThanCurrentMinimum(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_MINIMUM, value=300)
        self._login_as_admin()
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
                member=member, transaction_type=kind, amount=amount, valid_at=TODAY
            )

        result_ids = self._get_result_ids(deposit_status="outstanding")

        self.assertEqual([outstanding.id], result_ids)

    def test_get_depositStatusFilterWhileDepositsDisabled_filterIgnored(self):
        admin = self._login_as_admin()

        result_ids = self._get_result_ids(deposit_status="outstanding")

        self.assertEqual([admin.id], result_ids)

    def test_get_cooperativeSupportingMemberFilter_returnsShareholdersWithoutActiveOrFutureSubscription(
        self,
    ):
        self._login_as_admin()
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
            CoopShareTransactionFactory.create(member=member)
        for member, start_date in (
            (member_with_subscription, datetime.date(year=2023, month=1, day=1)),
            (member_with_past_subscription, datetime.date(year=2022, month=1, day=1)),
            (member_with_future_subscription, datetime.date(year=2024, month=1, day=1)),
        ):
            SubscriptionFactory.create(
                member=member,
                period=GrowingPeriodFactory.create(
                    start_date=start_date,
                    end_date=start_date.replace(month=12, day=31),
                ),
            )
        MemberFactory.create()

        result_ids = self._get_result_ids(membership_type="foerdermitglied")

        self.assertCountEqual(
            [supporting_member.id, member_with_past_subscription.id], result_ids
        )

    def test_get_associationWithoutSupportingTypeAndSupportingMemberFilter_returnsMembersWithoutActiveOrFutureSubscription(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._login_as_admin()
        supporting_membership = AssociationMembershipFactory.create(
            start_date=datetime.date(year=2023, month=1, day=1)
        )
        membership_with_subscription = AssociationMembershipFactory.create(
            start_date=datetime.date(year=2023, month=1, day=1)
        )
        SubscriptionFactory.create(
            member=membership_with_subscription.member,
            period=GrowingPeriodFactory.create(
                start_date=datetime.date(year=2023, month=1, day=1),
                end_date=datetime.date(year=2023, month=12, day=31),
            ),
        )
        membership_with_future_subscription = AssociationMembershipFactory.create(
            start_date=datetime.date(year=2023, month=1, day=1)
        )
        SubscriptionFactory.create(
            member=membership_with_future_subscription.member,
            period=GrowingPeriodFactory.create(
                start_date=datetime.date(year=2024, month=1, day=1),
                end_date=datetime.date(year=2024, month=12, day=31),
            ),
        )
        MemberFactory.create()

        result_ids = self._get_result_ids(membership_type="foerdermitglied")

        self.assertEqual([supporting_membership.member.id], result_ids)

    def test_get_membershipTypeNotOfferedOnThisInstance_returns400(self):
        self._login_as_admin()

        response = self._get(membership_type="no_membership")

        self.assertStatusCode(response, status.HTTP_400_BAD_REQUEST)

    def test_get_moreMembers_sameNumberOfQueries(self):
        self._login_as_admin()
        pickup_location = PickupLocationFactory.create()
        self._create_member_with_contract(pickup_location=pickup_location)
        with CaptureQueriesContext(connection) as queries_for_one_member:
            self._get()

        for _ in range(2):
            self._create_member_with_contract(pickup_location=pickup_location)
        with CaptureQueriesContext(connection) as queries_for_three_members:
            response = self._get()

        self.assertEqual(4, response.json()["count"])
        self.assertEqual(
            len(queries_for_one_member.captured_queries),
            len(queries_for_three_members.captured_queries),
        )
