import datetime
from unittest.mock import Mock, patch

from django.urls import reverse

from tapir.mail.triggers.transactional_trigger import TransactionalTrigger
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.models import WaitingListEntry
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductCapacityFactory,
    ProductPriceFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


@patch.object(TransactionalTrigger, "fire_action", autospec=True)
class TestJoinWaitingListForRenewalView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        # More than 61 days before the next growing period:
        # it can't be chosen in the BestellWizard yet, but the renewal notice is already visible
        mock_timezone(self, datetime.datetime(year=2026, month=12, day=22))
        current_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=3, day=2),
            end_date=datetime.date(year=2027, month=2, day=28),
        )
        next_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=3, day=1),
            end_date=datetime.date(year=2028, month=2, day=27),
        )
        self.product = ProductPriceFactory.create(
            product__type__must_be_subscribed_to=True,
            size=1,
            valid_from=current_period.start_date,
        ).product
        self.capacity = ProductCapacityFactory.create(
            period=next_period, product_type=self.product.type, capacity=0
        )
        self.member = MemberFactory.create()
        SubscriptionFactory.create(
            member=self.member,
            period=current_period,
            product=self.product,
            quantity=2,
        )

    def _post(self):
        return self.client.post(
            reverse("waiting_list:join_for_renewal", args=[self.member.id])
        )

    def _assert_entry_created(self):
        entry = WaitingListEntry.objects.get()
        self.assertEqual(self.member, entry.member)
        self.assertEqual(
            datetime.date(year=2027, month=3, day=1), entry.desired_start_date
        )
        self.assertEqual(
            [(self.product.id, 2)],
            list(entry.product_wishes.values_list("product_id", "quantity")),
        )
        self.assertFalse(entry.pickup_location_wishes.exists())

    def test_post_loggedInAsSelf_createsEntryAndSendsConfirmationMail(
        self, mock_fire_action: Mock
    ):
        self.client.force_login(self.member)

        response = self._post()

        self.assertRedirects(
            response,
            reverse("wirgarten:member_detail", args=[self.member.id]),
            fetch_redirect_response=False,
        )
        self._assert_entry_created()
        mock_fire_action.assert_called_once()
        trigger_data = mock_fire_action.call_args.kwargs["trigger_data"]
        self.assertEqual(
            Events.CONFIRMATION_REGISTRATION_IN_WAITING_LIST, trigger_data.key
        )
        self.assertEqual(self.member.id, trigger_data.recipient_id_in_base_queryset)
        self.assertEqual("01.03.2027", trigger_data.token_data["desired_start_date"])

    def test_post_loggedInAsAdmin_createsEntryForTheMember(self, _: Mock):
        self.client.force_login(MemberFactory.create(is_superuser=True))

        self._post()

        self._assert_entry_created()

    def test_post_sentTwice_createsOnlyOneEntry(self, mock_fire_action: Mock):
        self.client.force_login(self.member)

        self._post()
        response = self._post()

        self.assertStatusCode(response, 302)
        self._assert_entry_created()
        mock_fire_action.assert_called_once()

    def test_post_capacityIsFreeAgain_createsNoEntry(self, mock_fire_action: Mock):
        self.capacity.capacity = 10
        self.capacity.save()
        self.client.force_login(self.member)

        response = self._post()

        self.assertStatusCode(response, 302)
        self.assertFalse(WaitingListEntry.objects.exists())
        mock_fire_action.assert_not_called()

    def test_post_loggedInAsAnotherMember_returns403(self, _: Mock):
        self.client.force_login(MemberFactory.create(is_superuser=False))

        response = self._post()

        self.assertStatusCode(response, 403)
        self.assertFalse(WaitingListEntry.objects.exists())

    def test_post_notLoggedIn_redirectsToLogin(self, _: Mock):
        response = self._post()

        self.assertStatusCode(response, 302)
        self.assertNotIn(self.member.id, response.url.split("?")[0])
        self.assertFalse(WaitingListEntry.objects.exists())

    def test_get_loggedInAsSelf_returns405(self, _: Mock):
        self.client.force_login(self.member)

        response = self.client.get(
            reverse("waiting_list:join_for_renewal", args=[self.member.id])
        )

        self.assertStatusCode(response, 405)
        self.assertFalse(WaitingListEntry.objects.exists())
