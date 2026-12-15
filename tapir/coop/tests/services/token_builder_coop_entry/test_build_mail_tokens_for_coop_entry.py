import datetime
from unittest.mock import patch, MagicMock

from tapir.coop.services.token_builder_coop_entry import TokenBuilderCoopEntry
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import (
    CoopShareTransactionFactory,
    MemberFactory,
    PaymentFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest


@patch.object(
    TokenBuilderCoopEntry,
    "build_membership_start_date",
    autospec=True,
    return_value="test start date",
)
class TestBuildMailTokensForCoopEntry(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def test_buildMailTokensForCoopEntry_noNewCoopShares_coopShareTokensSayNoNewShares(
        self, mock_build_membership_start_date: MagicMock
    ):
        member = MemberFactory.create()
        cache = {}

        tokens = TokenBuilderCoopEntry.build_mail_tokens_for_coop_entry(
            member=member,
            coop_share_transaction=None,
            association_membership=None,
            cache=cache,
        )

        for token in [
            "number_of_coop_shares",
            "price_of_a_coop_share",
            "total_cost",
            "coop_shares_payment_method",
        ]:
            self.assertEqual(
                "Du hast keine neuen Genossenschaftsanteile gezeichnet",
                tokens[token],
            )
        self.assertEqual("test start date", tokens["membership_start_date"])
        mock_build_membership_start_date.assert_called_once_with(
            member=member, cache=cache
        )

    def test_buildMailTokensForCoopEntry_newCoopShares_coopShareTokensDescribeTheShares(
        self, _: MagicMock
    ):
        transaction = CoopShareTransactionFactory.create(
            quantity=3,
            share_price=50,
            valid_at=datetime.date(year=2025, month=7, day=1),
        )
        PaymentFactory.create(coop_share_transaction=transaction)

        tokens = TokenBuilderCoopEntry.build_mail_tokens_for_coop_entry(
            member=transaction.member,
            coop_share_transaction=transaction,
            association_membership=None,
            cache={},
        )

        self.assertEqual(3, tokens["number_of_coop_shares"])
        self.assertEqual("50,00", tokens["price_of_a_coop_share"])
        self.assertEqual("150,00", tokens["total_cost"])
        self.assertEqual("einmalig", tokens["coop_shares_payment_method"])
        self.assertEqual("test start date", tokens["membership_start_date"])
