import datetime

from tapir.bidding_round.config import BIDDING_ROUND_STATUS_ACTIVE
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.tests.factories import BiddingRoundFactory
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestGetCurrentOpenRound(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_getCurrentOpenRound_startInTheFuture_returnsNone(self):
        now = get_now(cache={})
        BiddingRoundFactory.create(
            status=BIDDING_ROUND_STATUS_ACTIVE,
            start_at=now + datetime.timedelta(days=1),
            end_at=now + datetime.timedelta(days=2),
        )

        self.assertIsNone(BiddingRoundService.get_current_open_round(cache={}))

    def test_getCurrentOpenRound_default_returnsTheOpenRound(self):
        now = get_now(cache={})
        bidding_round = BiddingRoundFactory.create(
            status=BIDDING_ROUND_STATUS_ACTIVE,
            start_at=now - datetime.timedelta(days=1),
            end_at=now + datetime.timedelta(days=1),
        )

        self.assertEqual(
            bidding_round, BiddingRoundService.get_current_open_round(cache={})
        )
