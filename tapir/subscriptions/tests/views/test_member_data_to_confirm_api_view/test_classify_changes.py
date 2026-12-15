import datetime

from tapir.subscriptions.services.unconfirmed_changes_provider import (
    MemberPendingChanges,
)
from tapir.subscriptions.views.confirmations import (
    MemberDataToConfirmApiView,
    ProductTypeSubscriptionChange,
)
from tapir.wirgarten.tests.factories import (
    ProductTypeFactory,
    SubscriptionFactory,
    MemberFactory,
)
from tapir.wirgarten.tests.test_utils import TapirUnitTest


class TestClassifyChanges(TapirUnitTest):
    def test_classifyChanges_productTypeHasOnlyCreations_allChangesAddedToCreations(
        self,
    ):
        subscription = SubscriptionFactory.build()
        pending_changes = MemberPendingChanges(
            member=MemberFactory.build(), subscription_creations=[subscription]
        )

        result = MemberDataToConfirmApiView._classify_changes(pending_changes)

        self.assertEqual([], result.cancellations)
        self.assertEqual([], result.changes)
        self.assertEqual([subscription], result.creations)

    def test_classifyChanges_productTypeHasOnlyCancellations_allChangesAddedToCancellations(
        self,
    ):
        subscription = SubscriptionFactory.build()
        pending_changes = MemberPendingChanges(
            member=MemberFactory.build(), subscription_cancellations=[subscription]
        )

        result = MemberDataToConfirmApiView._classify_changes(pending_changes)

        self.assertEqual([subscription], result.cancellations)
        self.assertEqual([], result.changes)
        self.assertEqual([], result.creations)

    def test_classifyChanges_creationStartsTheDayAfterCancellationEnds_bothAddedToChanges(
        self,
    ):
        product_type = ProductTypeFactory.build()
        creation = SubscriptionFactory.build(
            product__type=product_type,
            start_date=datetime.date(year=2026, month=7, day=1),
        )
        cancellation = SubscriptionFactory.build(
            product__type=product_type,
            end_date=datetime.date(year=2026, month=6, day=30),
        )
        other_type_creation = SubscriptionFactory.build()
        pending_changes = MemberPendingChanges(
            member=MemberFactory.build(),
            subscription_creations=[creation, other_type_creation],
            subscription_cancellations=[cancellation],
        )

        result = MemberDataToConfirmApiView._classify_changes(pending_changes)

        self.assertEqual([], result.cancellations)
        self.assertEqual(
            [
                ProductTypeSubscriptionChange(
                    product_type=product_type,
                    subscription_cancellations=[cancellation],
                    subscription_creations=[creation],
                )
            ],
            result.changes,
        )
        self.assertEqual([other_type_creation], result.creations)

    def test_classifyChanges_creationAndCancellationOfSameProductTypeAreNotAdjacent_keptSeparate(
        self,
    ):
        product_type = ProductTypeFactory.build()
        creation = SubscriptionFactory.build(
            product__type=product_type,
            start_date=datetime.date(year=2025, month=4, day=1),
            end_date=datetime.date(year=2026, month=3, day=31),
        )
        cancellation = SubscriptionFactory.build(
            product__type=product_type,
            start_date=datetime.date(year=2026, month=4, day=1),
            end_date=datetime.date(year=2027, month=3, day=31),
        )
        pending_changes = MemberPendingChanges(
            member=MemberFactory.build(),
            subscription_creations=[creation],
            subscription_cancellations=[cancellation],
        )

        result = MemberDataToConfirmApiView._classify_changes(pending_changes)

        self.assertEqual([cancellation], result.cancellations)
        self.assertEqual([], result.changes)
        self.assertEqual([creation], result.creations)

    def test_classifyChanges_someCancellationsAreLinkedToACreation_onlyLinkedOnesAddedToChanges(
        self,
    ):
        product_type = ProductTypeFactory.build()
        creation = SubscriptionFactory.build(
            product__type=product_type,
            start_date=datetime.date(year=2026, month=7, day=1),
        )
        linked_cancellation = SubscriptionFactory.build(
            product__type=product_type,
            end_date=datetime.date(year=2026, month=6, day=30),
        )
        unlinked_cancellation = SubscriptionFactory.build(
            product__type=product_type,
            end_date=datetime.date(year=2027, month=3, day=31),
        )
        pending_changes = MemberPendingChanges(
            member=MemberFactory.build(),
            subscription_creations=[creation],
            subscription_cancellations=[linked_cancellation, unlinked_cancellation],
        )

        result = MemberDataToConfirmApiView._classify_changes(pending_changes)

        self.assertEqual([unlinked_cancellation], result.cancellations)
        self.assertEqual(
            [
                ProductTypeSubscriptionChange(
                    product_type=product_type,
                    subscription_cancellations=[linked_cancellation],
                    subscription_creations=[creation],
                )
            ],
            result.changes,
        )
        self.assertEqual([], result.creations)
