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

    def test_classifyChanges_productTypeHasBothCreationsAndCancellations_allChangesAddedToChanges(
        self,
    ):
        product_type = ProductTypeFactory.build()
        creation = SubscriptionFactory.build(product__type=product_type)
        cancellation = SubscriptionFactory.build(product__type=product_type)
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
