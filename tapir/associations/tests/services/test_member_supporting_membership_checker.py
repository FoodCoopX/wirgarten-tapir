import datetime

from django.core.exceptions import ValidationError

from tapir.associations.services.member_supporting_membership_checker import (
    MemberSupportingMembershipChecker,
)
from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestMemberSupportingMembershipChecker(TapirIntegrationTest):
    REFERENCE_DATE = datetime.date(year=2027, month=6, day=15)

    def test_isSupportingMember_noMembership_returnsFalse(self):
        member = MemberFactory.create()

        self.assertFalse(
            MemberSupportingMembershipChecker.is_supporting_member(
                member=member, reference_date=self.REFERENCE_DATE, cache={}
            )
        )

    def test_isSupportingMember_supportingMembershipActive_returnsTrue(self):
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=True,
            start_date=self.REFERENCE_DATE - datetime.timedelta(days=1),
            end_date=None,
        )

        self.assertTrue(
            MemberSupportingMembershipChecker.is_supporting_member(
                member=member, reference_date=self.REFERENCE_DATE, cache={}
            )
        )

    def test_isSupportingMember_nonSupportingMembershipActive_returnsFalse(self):
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=False,
            start_date=self.REFERENCE_DATE - datetime.timedelta(days=1),
            end_date=None,
        )

        self.assertFalse(
            MemberSupportingMembershipChecker.is_supporting_member(
                member=member, reference_date=self.REFERENCE_DATE, cache={}
            )
        )

    def test_isSupportingMember_supportingMembershipStartsLater_returnsFalse(self):
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=True,
            start_date=self.REFERENCE_DATE + datetime.timedelta(days=1),
            end_date=None,
        )

        self.assertFalse(
            MemberSupportingMembershipChecker.is_supporting_member(
                member=member, reference_date=self.REFERENCE_DATE, cache={}
            )
        )

    def test_isSupportingMember_supportingMembershipEndedBefore_returnsFalse(self):
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=True,
            start_date=self.REFERENCE_DATE - datetime.timedelta(days=10),
            end_date=self.REFERENCE_DATE - datetime.timedelta(days=1),
        )

        self.assertFalse(
            MemberSupportingMembershipChecker.is_supporting_member(
                member=member, reference_date=self.REFERENCE_DATE, cache={}
            )
        )

    def test_validateCanConcludeProductContract_supportingMember_raisesError(self):
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=True,
            start_date=self.REFERENCE_DATE,
            end_date=None,
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Fördermitglieder können keine Produktverträge abschließen",
        ):
            MemberSupportingMembershipChecker.validate_can_conclude_product_contract(
                member=member,
                contract_start_date=self.REFERENCE_DATE,
                cache={},
            )

    def test_validateCanConcludeProductContract_nonSupportingMember_doesNothing(
        self,
    ):
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=False,
            start_date=self.REFERENCE_DATE,
            end_date=None,
        )

        MemberSupportingMembershipChecker.validate_can_conclude_product_contract(
            member=member,
            contract_start_date=self.REFERENCE_DATE,
            cache={},
        )

    def test_getNextNonSupportingMembershipStartDate_futureChange_returnsStartDate(
        self,
    ):
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=True,
            start_date=self.REFERENCE_DATE - datetime.timedelta(days=1),
            end_date=self.REFERENCE_DATE + datetime.timedelta(days=9),
        )
        expected_start_date = self.REFERENCE_DATE + datetime.timedelta(days=10)
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=False,
            start_date=expected_start_date,
            end_date=None,
        )

        self.assertEqual(
            expected_start_date,
            MemberSupportingMembershipChecker.get_next_non_supporting_membership_start_date(
                member=member, reference_date=self.REFERENCE_DATE, cache={}
            ),
        )

    def test_getNextNonSupportingMembershipStartDate_noFutureChange_returnsNone(self):
        member = MemberFactory.create()
        AssociationMembershipFactory.create(
            member=member,
            type__is_supporting_membership=True,
            start_date=self.REFERENCE_DATE - datetime.timedelta(days=1),
            end_date=None,
        )

        self.assertIsNone(
            MemberSupportingMembershipChecker.get_next_non_supporting_membership_start_date(
                member=member, reference_date=self.REFERENCE_DATE, cache={}
            )
        )
