from tapir.waiting_list.services.renewal_waiting_list_service import (
    RenewalWaitingListService,
)
from tapir.waiting_list.tests.factories import WaitingListEntryFactory
from tapir.wirgarten.models import (
    WaitingListPickupLocationWish,
    WaitingListProductWish,
)
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    PickupLocationFactory,
    ProductFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


class TestIsMemberWaitingForProductType(TapirIntegrationTest):
    def setUp(self):
        super().setUp()
        self.member = MemberFactory.create()
        self.product = ProductFactory.create()

    def _create_entry_with_product_wish(self, product, **kwargs):
        entry = WaitingListEntryFactory.create(**kwargs)
        WaitingListProductWish.objects.create(
            waiting_list_entry=entry, product=product, quantity=1
        )

    def _is_waiting(self):
        return RenewalWaitingListService.is_member_waiting_for_product_type(
            member=self.member, product_type=self.product.type
        )

    def test_isMemberWaitingForProductType_entryLinkedToMember_returnsTrue(self):
        self._create_entry_with_product_wish(self.product, member=self.member, email="")

        self.assertTrue(self._is_waiting())

    def test_isMemberWaitingForProductType_entryWithSameEmailAddress_returnsTrue(self):
        self._create_entry_with_product_wish(self.product, email=self.member.email)

        self.assertTrue(self._is_waiting())

    def test_isMemberWaitingForProductType_entryWithoutAnyWish_returnsTrue(self):
        WaitingListEntryFactory.create(member=self.member)

        self.assertTrue(self._is_waiting())

    def test_isMemberWaitingForProductType_entryOfAnotherMember_returnsFalse(self):
        self._create_entry_with_product_wish(
            self.product, member=MemberFactory.create()
        )

        self.assertFalse(self._is_waiting())

    def test_isMemberWaitingForProductType_waitingForAnotherProductType_returnsFalse(
        self,
    ):
        self._create_entry_with_product_wish(
            ProductFactory.create(), member=self.member
        )

        self.assertFalse(self._is_waiting())

    def test_isMemberWaitingForProductType_waitingForPickupLocationOnly_returnsFalse(
        self,
    ):
        WaitingListPickupLocationWish.objects.create(
            waiting_list_entry=WaitingListEntryFactory.create(member=self.member),
            pickup_location=PickupLocationFactory.create(),
            priority=1,
        )

        self.assertFalse(self._is_waiting())
