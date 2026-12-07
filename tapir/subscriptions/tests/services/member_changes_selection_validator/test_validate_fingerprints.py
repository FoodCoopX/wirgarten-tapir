import datetime

from django.core.exceptions import ValidationError

from tapir.subscriptions.services.member_changes_selection_validator import (
    MemberChangesSelectionValidator,
)
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    MemberPendingChanges,
    UnconfirmedChangesProvider,
)
from tapir.wirgarten.tests.factories import MemberFactory, SubscriptionFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestValidateFingerprints(TapirUnitTest):
    def test_validateFingerprints_allFingerprintsMatch_doesNotRaise(self):
        changes_1 = self._build_pending_changes(member_no=1)
        changes_2 = self._build_pending_changes(member_no=2)

        MemberChangesSelectionValidator.validate_fingerprints(
            selected_fingerprints={
                changes_1.member.id: UnconfirmedChangesProvider.build_fingerprint(
                    changes_1
                ),
                changes_2.member.id: UnconfirmedChangesProvider.build_fingerprint(
                    changes_2
                ),
            },
            pending_changes_by_member={
                changes_1.member.id: changes_1,
                changes_2.member.id: changes_2,
            },
        )

    def test_validateFingerprints_fingerprintMismatch_raisesWithMemberNames(self):
        matching_changes = self._build_pending_changes(member_no=1)
        outdated_changes = self._build_pending_changes(member_no=2)

        with self.assertRaisesMessage(
            ValidationError,
            "Die offenen Änderungen folgender Mitglieder haben sich in der Zwischenzeit geändert: "
            "Anna Muster #2. Bitte die Liste neu laden und erneut prüfen.",
        ):
            MemberChangesSelectionValidator.validate_fingerprints(
                selected_fingerprints={
                    matching_changes.member.id: UnconfirmedChangesProvider.build_fingerprint(
                        matching_changes
                    ),
                    outdated_changes.member.id: "outdated fingerprint",
                },
                pending_changes_by_member={
                    matching_changes.member.id: matching_changes,
                    outdated_changes.member.id: outdated_changes,
                },
            )

    def test_validateFingerprints_memberWithoutPendingChanges_raises(self):
        changes = self._build_pending_changes(member_no=1)

        with self.assertRaisesMessage(
            ValidationError,
            "Für mindestens ein ausgewähltes Mitglied gibt es keine offenen Änderungen mehr. "
            "Bitte die Liste neu laden und erneut prüfen.",
        ):
            MemberChangesSelectionValidator.validate_fingerprints(
                selected_fingerprints={
                    changes.member.id: UnconfirmedChangesProvider.build_fingerprint(
                        changes
                    ),
                    "member_without_changes": "fingerprint",
                },
                pending_changes_by_member={changes.member.id: changes},
            )

    @staticmethod
    def _build_pending_changes(member_no: int) -> MemberPendingChanges:
        member = MemberFactory.build(
            first_name="Anna", last_name="Muster", member_no=member_no
        )
        return MemberPendingChanges(
            member=member,
            subscription_creations=[
                SubscriptionFactory.build(
                    member=member,
                    updated_at=datetime.datetime(
                        year=2026, month=3, day=4, tzinfo=datetime.UTC
                    ),
                )
            ],
        )
