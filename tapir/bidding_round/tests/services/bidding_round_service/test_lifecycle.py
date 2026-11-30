from django.core.exceptions import ValidationError

from tapir.bidding_round.config import (
    BIDDING_ROUND_STATUS_ACTIVE,
    BIDDING_ROUND_STATUS_CLOSED,
)
from tapir.bidding_round.services.bidding_round_service import BiddingRoundService
from tapir.bidding_round.tests.factories import BiddingRoundFactory
from tapir.bidding_round.tests.helpers import add_round_price
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_now


class TestBiddingRoundLifecycle(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_startRound_withoutTargetAmount_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create(target_amount_per_year=None)
        add_round_price(bidding_round)

        with self.assertRaisesMessage(
            ValidationError,
            "Vor dem Start der Runde ist ein zu deckendes Jahresbudget erforderlich.",
        ):
            BiddingRoundService.start_round(bidding_round, cache={})

    def test_startRound_withoutPrices_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create()

        with self.assertRaisesMessage(
            ValidationError,
            "Vor dem Start der Runde muss mindestens ein Produkt mit Preis und Größe konfiguriert sein.",
        ):
            BiddingRoundService.start_round(bidding_round, cache={})

    def test_startRound_default_setsStatusActive(self):
        bidding_round = BiddingRoundFactory.create()
        add_round_price(bidding_round)

        BiddingRoundService.start_round(bidding_round, cache={})
        bidding_round.refresh_from_db()

        self.assertEqual(BIDDING_ROUND_STATUS_ACTIVE, bidding_round.status)

    def test_startRound_whenAnotherRoundIsActive_raisesValidationError(self):
        BiddingRoundFactory.create(status=BIDDING_ROUND_STATUS_ACTIVE)
        bidding_round = BiddingRoundFactory.create()
        add_round_price(bidding_round)

        with self.assertRaisesMessage(
            ValidationError, "Es ist bereits eine andere Beitragsrunde aktiv."
        ):
            BiddingRoundService.start_round(bidding_round, cache={})

    def test_closeRound_default_setsStatusClosed(self):
        bidding_round = BiddingRoundFactory.create(status=BIDDING_ROUND_STATUS_ACTIVE)

        BiddingRoundService.close_round(bidding_round, cache={})
        bidding_round.refresh_from_db()

        self.assertEqual(BIDDING_ROUND_STATUS_CLOSED, bidding_round.status)

    def test_closeRound_whenRoundIsNotActive_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create()

        with self.assertRaisesMessage(
            ValidationError, "Nur aktive Beitragsrunden können geschlossen werden."
        ):
            BiddingRoundService.close_round(bidding_round, cache={})

    def test_reopenRound_afterContractsWereCreated_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create(
            status=BIDDING_ROUND_STATUS_CLOSED, contracts_created_at=get_now(cache={})
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Eine Beitragsrunde kann nicht wieder geöffnet werden, sobald Verträge erstellt wurden.",
        ):
            BiddingRoundService.reopen_round(bidding_round, cache={})

    def test_reopenRound_default_setsStatusActive(self):
        bidding_round = BiddingRoundFactory.create(status=BIDDING_ROUND_STATUS_CLOSED)

        BiddingRoundService.reopen_round(bidding_round, cache={})
        bidding_round.refresh_from_db()

        self.assertEqual(BIDDING_ROUND_STATUS_ACTIVE, bidding_round.status)

    def test_deleteRound_withStatusActive_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create(status=BIDDING_ROUND_STATUS_ACTIVE)

        with self.assertRaisesMessage(
            ValidationError,
            "Beitragsrunden können nur im Status Konfiguration oder Abgeschlossen gelöscht werden.",
        ):
            BiddingRoundService.delete_round(bidding_round, cache={})

    def test_deleteRound_afterContractsWereCreated_raisesValidationError(self):
        bidding_round = BiddingRoundFactory.create(
            status=BIDDING_ROUND_STATUS_CLOSED, contracts_created_at=get_now(cache={})
        )

        with self.assertRaisesMessage(
            ValidationError,
            "Die Beitragsrunde kann nicht gelöscht werden, sobald Verträge erstellt wurden.",
        ):
            BiddingRoundService.delete_round(bidding_round, cache={})
