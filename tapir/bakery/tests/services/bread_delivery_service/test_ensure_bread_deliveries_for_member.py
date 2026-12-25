import datetime

from django.test import override_settings

from tapir.bakery.models import BreadChoiceChangedLogEntry, BreadDelivery
from tapir.bakery.services.breaddelivery_service import BreadDeliveryService
from tapir.bakery.tests.factories import BreadFactory
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductFactory,
    ProductTypeFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest

# Far enough ahead that every week of it is in the future.
START = datetime.date(2098, 12, 29)
END = START + datetime.timedelta(weeks=12)


@override_settings(BAKERY_ENABLED=True)
class TestEnsureBreadDeliveriesForMember(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        self.member = MemberFactory.create()
        self.period = GrowingPeriodFactory.create(start_date=START, end_date=END)
        self.product = ProductFactory.create(
            type=ProductTypeFactory.create(name="Brot", delivery_cycle="weekly")
        )
        self.bread = BreadFactory.create(name="Roggen")

    def _create_contract(self, start_date, quantity):
        return SubscriptionFactory.create(
            member=self.member,
            product=self.product,
            period=self.period,
            start_date=start_date,
            end_date=END,
            quantity=quantity,
        )

    def _sync(self):
        BreadDeliveryService.ensure_bread_deliveries_for_member(self.member, cache={})

    def _choose_in_last_week(self, subscription, slot_number):
        delivery = BreadDelivery.objects.filter(
            subscription=subscription, slot_number=slot_number
        ).last()
        delivery.bread = self.bread
        delivery.save()
        return delivery

    def _end_contract(self, subscription):
        change_date = START + datetime.timedelta(weeks=4)
        subscription.end_date = change_date - datetime.timedelta(days=1)
        subscription.save()
        self._sync()
        return change_date

    def test_ensureBreadDeliveriesForMember_contractReplaced_choiceMovesToTheNewContract(
        self,
    ):
        old_contract = self._create_contract(START, quantity=1)
        self._sync()
        chosen = self._choose_in_last_week(old_contract, slot_number=1)

        with self.captureOnCommitCallbacks(execute=True):
            change_date = self._end_contract(old_contract)
            new_contract = self._create_contract(change_date, quantity=2)
            self._sync()

        moved = BreadDelivery.objects.get(bread=self.bread)
        self.assertEqual(moved.subscription_id, new_contract.id)
        self.assertEqual(
            (moved.year, moved.delivery_week), (chosen.year, chosen.delivery_week)
        )
        self.assertFalse(BreadChoiceChangedLogEntry.objects.exists())

    def test_ensureBreadDeliveriesForMember_contractReplacedBeforeItStarts_choiceMovesToTheNewContract(
        self,
    ):
        old_contract = self._create_contract(START, quantity=1)
        self._sync()
        self._choose_in_last_week(old_contract, slot_number=1)

        with self.captureOnCommitCallbacks(execute=True):
            old_contract.delete()
            new_contract = self._create_contract(START, quantity=2)
            self._sync()

        moved = BreadDelivery.objects.get(bread=self.bread)
        self.assertEqual(moved.subscription_id, new_contract.id)
        self.assertFalse(BreadChoiceChangedLogEntry.objects.exists())

    def test_ensureBreadDeliveriesForMember_contractEnds_logsTheLostChoice(self):
        contract = self._create_contract(START, quantity=1)
        self._sync()
        chosen = self._choose_in_last_week(contract, slot_number=1)

        with self.captureOnCommitCallbacks(execute=True):
            self._end_contract(contract)

        self.assertFalse(BreadDelivery.objects.filter(bread=self.bread).exists())
        log_entry = BreadChoiceChangedLogEntry.objects.get()
        self.assertEqual(log_entry.user_id, self.member.id)
        self.assertEqual(log_entry.delivery_week, chosen.delivery_week)
        self.assertEqual(
            (log_entry.old_bread_name, log_entry.new_bread_name), ("Roggen", "")
        )

    def test_ensureBreadDeliveriesForMember_fewerShares_dropsTheSlotWithoutAChoice(
        self,
    ):
        contract = self._create_contract(START, quantity=2)
        self._sync()
        self._choose_in_last_week(contract, slot_number=2)

        contract.quantity = 1
        contract.save()
        self._sync()

        kept = BreadDelivery.objects.get(bread=self.bread)
        self.assertEqual(kept.slot_number, 1)
        self.assertFalse(BreadChoiceChangedLogEntry.objects.exists())
