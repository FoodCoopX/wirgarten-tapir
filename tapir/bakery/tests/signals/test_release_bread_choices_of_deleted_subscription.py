from django.test import override_settings
from django.urls import reverse

from tapir.bakery.models import BreadChoiceChangedLogEntry
from tapir.bakery.tests.factories import BreadDeliveryFactory, BreadFactory
from tapir.wirgarten.models import Member, Subscription
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@override_settings(BAKERY_ENABLED=True)
class TestReleaseBreadChoicesOfDeletedSubscription(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def _create_choice(self, year):
        return BreadDeliveryFactory.create(
            year=year, delivery_week=10, bread=BreadFactory.create(name="Roggen")
        )

    def test_releaseBreadChoicesOfDeletedSubscription_futureChoice_isLogged(self):
        delivery = self._create_choice(year=2099)
        member = delivery.subscription.member

        with self.captureOnCommitCallbacks(execute=True):
            delivery.subscription.delete()

        log_entry = BreadChoiceChangedLogEntry.objects.get()
        self.assertEqual(log_entry.user_id, member.id)
        self.assertEqual(log_entry.old_bread_name, "Roggen")

    def test_releaseBreadChoicesOfDeletedSubscription_deletedAsQueryset_isLogged(self):
        delivery = self._create_choice(year=2099)

        with self.captureOnCommitCallbacks(execute=True):
            Subscription.objects.filter(id=delivery.subscription_id).delete()

        self.assertEqual(BreadChoiceChangedLogEntry.objects.count(), 1)

    def test_releaseBreadChoicesOfDeletedSubscription_pastChoice_isNotLogged(self):
        delivery = self._create_choice(year=2020)

        with self.captureOnCommitCallbacks(execute=True):
            delivery.subscription.delete()

        self.assertFalse(BreadChoiceChangedLogEntry.objects.exists())

    def test_releaseBreadChoicesOfDeletedSubscription_memberDeletedByAnAdmin_deletesTheMember(
        self,
    ):
        member = self._create_choice(year=2099).subscription.member
        self.client.force_login(MemberFactory.create(is_superuser=True))

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.delete(
                reverse("coop:delete_member") + f"?member_id={member.id}"
            )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Member.objects.filter(id=member.id).exists())
        self.assertFalse(BreadChoiceChangedLogEntry.objects.exists())
