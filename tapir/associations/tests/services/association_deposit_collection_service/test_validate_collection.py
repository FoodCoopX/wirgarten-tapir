import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.core.exceptions import ValidationError

from tapir.associations.services.association_deposit_collection_service import (
    AssociationDepositCollectionService,
)
from tapir.associations.services.association_deposit_payment_creator import (
    AssociationDepositPaymentCreator,
)
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.utils.tests_utils import mock_parameter_value
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirUnitTest, mock_timezone


class TestValidateCollection(TapirUnitTest):
    def setUp(self):
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(2026, 11, 5, 12))
        self.member = MemberFactory.build()
        self.cache = {}
        mock_parameter_value(
            cache=self.cache,
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS,
            value=LEGAL_STATUS_ASSOCIATION,
        )
        mock_parameter_value(
            cache=self.cache, key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True
        )

    @patch.object(
        AssociationDepositCollectionService, "get_collectable_amount", autospec=True
    )
    @patch.object(AssociationDepositPaymentCreator, "validate_payment", autospec=True)
    def test_validateCollection_default_validatesConfirmedAmount(
        self,
        mock_validate_payment: MagicMock,
        mock_get_collectable_amount: MagicMock,
    ):
        mock_get_collectable_amount.return_value = Decimal("50")

        AssociationDepositCollectionService.validate_collection(
            member=self.member, amount=Decimal("50"), cache=self.cache
        )

        mock_validate_payment.assert_called_once_with(
            member=self.member, amount=Decimal("50"), cache=self.cache
        )

    @patch.object(
        AssociationDepositCollectionService, "get_collectable_amount", autospec=True
    )
    @patch.object(AssociationDepositPaymentCreator, "validate_payment", autospec=True)
    def test_validateCollection_changedAmount_rejectsStaleConfirmation(
        self,
        mock_validate_payment: MagicMock,
        mock_get_collectable_amount: MagicMock,
    ):
        mock_get_collectable_amount.return_value = Decimal("25")

        with self.assertRaisesMessage(
            ValidationError,
            "Der offene Einzugsbetrag hat sich geändert. Bitte lade die Mitgliedsdaten neu.",
        ):
            AssociationDepositCollectionService.validate_collection(
                member=self.member, amount=Decimal("50"), cache=self.cache
            )

        mock_validate_payment.assert_not_called()

    def test_validateCollection_disabledDeposits_rejectsCollection(self):
        mock_parameter_value(
            cache=self.cache, key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=False
        )

        with self.assertRaisesMessage(
            ValidationError, "Vereinseinlagen sind nicht aktiviert."
        ):
            AssociationDepositCollectionService.validate_collection(
                member=self.member, amount=Decimal("50"), cache=self.cache
            )
