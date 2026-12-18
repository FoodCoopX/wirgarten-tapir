import datetime
from unittest.mock import patch, MagicMock

from tapir.mail.triggers.transactional_trigger import TransactionalTrigger

from tapir.wirgarten.constants import WEEKLY
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.service.member import send_contract_change_confirmation
from tapir.wirgarten.tests.factories import (
    GrowingPeriodFactory,
    MemberFactory,
    MemberPickupLocationFactory,
    ProductFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


@patch.object(TransactionalTrigger, "fire_action", autospec=True)
class TestSendContractChangeConfirmation(TapirIntegrationTest):
    CHANGE_DATE = datetime.date(year=2030, month=6, day=10)

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        ParameterDefinitions().import_definitions(bulk_create=True)
        cls.product = ProductFactory.create(type__delivery_cycle=WEEKLY[0])
        cls.growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2030, month=1, day=1)
        )
        cls.next_growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2031, month=1, day=1)
        )

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(year=2030, month=6, day=1))
        self.member = MemberFactory.create()
        MemberPickupLocationFactory.create(
            member=self.member, valid_from=datetime.date(year=2029, month=1, day=1)
        )

    def test_sendContractChangeConfirmation_changeIncludesTheRenewalForTheNextPeriod_changeValidFromIsTheEarliestStartDate(
        self, mock_fire_action: MagicMock
    ):
        change = SubscriptionFactory.create(
            member=self.member,
            period=self.growing_period,
            product=self.product,
            start_date=self.CHANGE_DATE,
        )
        renewal = SubscriptionFactory.create(
            member=self.member, period=self.next_growing_period, product=self.product
        )

        send_contract_change_confirmation(
            member=self.member, subs=[renewal, change], cache={}
        )

        self.assert_mail_event_has_been_triggered(
            mock_fire_action=mock_fire_action, key=Events.MEMBERAREA_CHANGE_CONTRACT
        )
        token_data = mock_fire_action.call_args.kwargs["trigger_data"].token_data
        self.assertEqual("KW 24 (10.06.2030)", token_data["change_valid_from"])
        self.assertEqual("10.06.2030", token_data["contract_start_date"])
