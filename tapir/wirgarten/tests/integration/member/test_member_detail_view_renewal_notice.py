import datetime

from django.urls import reverse

from tapir.waiting_list.tests.factories import WaitingListEntryFactory
from tapir.wirgarten.models import WaitingListProductWish
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    ProductCapacityFactory,
    ProductFactory,
    ProductPriceFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestMemberDetailViewRenewalNotice(TapirIntegrationTest):
    RENEW_BUTTON = "Jetzt Ernteanteil verlängern"
    JOIN_WAITING_LIST_BUTTON = "Ja, ich möchte auf die Warteliste!"
    UNKNOWN_TEXT = "dein Ernteanteil läuft bald aus!"
    CANCELLED_TEXT = "Schade, dass du gehst"
    RENEWED_TEXT = "Schön, dass du dabeibleibst"
    NO_CAPACITY_TEXT = "Wir haben keine Ernteanteile mehr"
    WAITING_LIST_TEXT = "Du stehst auf der Warteliste für neue Ernteanteile."

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(self, datetime.datetime(year=2026, month=12, day=22))
        self._set_parameter(ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, False)
        self._set_parameter(ParameterKeys.TRIAL_PERIOD_ENABLED, False)
        self._set_parameter(ParameterKeys.INVOICE_ENABLED, False)

        self.current_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2026, month=3, day=2),
            end_date=datetime.date(year=2027, month=2, day=28),
        )
        self.next_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=3, day=1),
            end_date=datetime.date(year=2028, month=2, day=27),
        )
        self.product = ProductPriceFactory.create(
            product__name="M-Anteil",
            product__type__name="Ernteanteile",
            product__type__must_be_subscribed_to=True,
            size=1,
            valid_from=self.current_period.start_date,
        ).product
        ProductCapacityFactory.create(
            period=self.current_period, product_type=self.product.type, capacity=100
        )
        self.next_capacity = ProductCapacityFactory.create(
            period=self.next_period, product_type=self.product.type, capacity=100
        )

        self.member = MemberFactory.create()
        self.subscription = SubscriptionFactory.create(
            member=self.member,
            period=self.current_period,
            product=self.product,
            quantity=2,
        )

    def _cancel_subscription(self):
        self.subscription.cancellation_ts = datetime.datetime(
            year=2026, month=12, day=20, tzinfo=datetime.timezone.utc
        )
        self.subscription.save()

    def _fill_next_growing_period(self):
        self.next_capacity.capacity = 0
        self.next_capacity.save()

    def _create_waiting_list_entry(self, product):
        entry = WaitingListEntryFactory.create(member=self.member, email="")
        WaitingListProductWish.objects.create(
            waiting_list_entry=entry, product=product, quantity=1
        )

    def _assert_page_shows(self, *expected_texts):
        self.client.force_login(self.member)
        response = self.client.get(
            reverse("wirgarten:member_detail", args=[self.member.id])
        )

        self.assertStatusCode(response, 200)
        for text in [
            self.RENEW_BUTTON,
            self.JOIN_WAITING_LIST_BUTTON,
            self.UNKNOWN_TEXT,
            self.CANCELLED_TEXT,
            self.RENEWED_TEXT,
            self.NO_CAPACITY_TEXT,
            self.WAITING_LIST_TEXT,
        ]:
            if text in expected_texts:
                self.assertContains(response, text)
            else:
                self.assertNotContains(response, text)
        return response

    def test_get_notRenewedAndFreeCapacity_offersRenewal(self):
        self._assert_page_shows(self.UNKNOWN_TEXT, self.RENEW_BUTTON)

    def test_get_cancelledAndFreeCapacity_offersRenewal(self):
        self._cancel_subscription()

        self._assert_page_shows(self.CANCELLED_TEXT, self.RENEW_BUTTON)

    def test_get_renewed_showsRenewalConfirmation(self):
        SubscriptionFactory.create(
            member=self.member, period=self.next_period, product=self.product
        )
        self._fill_next_growing_period()

        self._assert_page_shows(self.RENEWED_TEXT)

    def test_get_notRenewedAndNextGrowingPeriodFull_offersWaitingList(self):
        self._fill_next_growing_period()

        response = self._assert_page_shows(
            self.NO_CAPACITY_TEXT, self.JOIN_WAITING_LIST_BUTTON
        )

        self.assertContains(response, "<li>2 × M-Anteil (Ernteanteile)</li>", html=True)
        self.assertContains(
            response, reverse("waiting_list:join_for_renewal", args=[self.member.id])
        )

    def test_get_cancelledAndNextGrowingPeriodFull_offersWaitingListInsteadOfRenewal(
        self,
    ):
        self._cancel_subscription()
        self._fill_next_growing_period()

        self._assert_page_shows(self.NO_CAPACITY_TEXT, self.JOIN_WAITING_LIST_BUTTON)

    def test_get_onWaitingListForHarvestShares_showsWaitingListConfirmation(self):
        self._fill_next_growing_period()
        self._create_waiting_list_entry(product=self.product)

        self._assert_page_shows(self.WAITING_LIST_TEXT)

    def test_get_cancelledAndOnWaitingList_showsWaitingListConfirmation(self):
        self._cancel_subscription()
        self._fill_next_growing_period()
        self._create_waiting_list_entry(product=self.product)

        self._assert_page_shows(self.WAITING_LIST_TEXT)

    def test_get_onWaitingListForOtherProductOnly_showsNoCapacityWithoutButton(self):
        self._fill_next_growing_period()
        self._create_waiting_list_entry(product=ProductFactory.create())

        self._assert_page_shows(self.NO_CAPACITY_TEXT)

    def test_get_automaticRenewalEnabled_showsNoRenewalNotice(self):
        self._set_parameter(ParameterKeys.SUBSCRIPTION_AUTOMATIC_RENEWAL, True)
        self._fill_next_growing_period()

        self._assert_page_shows()
