import datetime
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.core.exceptions import ValidationError
from django.urls import reverse

from tapir.accounts.models import TapirUser
from tapir.associations.services.association_deposit_collection_service import (
    AssociationDepositCollectionService,
)
from tapir.associations.tests.factories import AssociationMembershipFactory
from tapir.core.config import LEGAL_STATUS_ASSOCIATION
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


@patch.object(AssociationDepositCollectionService, "validate_collection", autospec=True)
@patch.object(AssociationDepositCollectionService, "create_payments", autospec=True)
class TestCollectAssociationDepositViewPost(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self):
        super().setUp()
        mock_timezone(test=self, now=datetime.datetime(2026, 11, 5, 12))
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self.member = MemberFactory.create()
        self.admin = MemberFactory.create(is_superuser=True)
        AssociationMembershipFactory.create(
            member=self.member, start_date=datetime.date(2026, 1, 1)
        )
        self.client.force_login(self.admin)
        self.url = reverse(
            "associations:collect_association_deposit", args=[self.member.id]
        )

    def test_post_default_validatesThenCreatesWithAdminAndRequestCache(
        self, mock_create_payments: MagicMock, mock_validate_collection: MagicMock
    ):
        response = self.client.post(
            self.url,
            {"amount": "50", "confirmation": True},
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        cache = mock_validate_collection.call_args.kwargs["cache"]
        mock_validate_collection.assert_called_once_with(
            member=self.member, amount=Decimal("50"), cache=cache
        )
        mock_create_payments.assert_called_once_with(
            member=self.member,
            actor=TapirUser.objects.get(id=self.admin.id),
            cache=cache,
        )

    def test_post_member_returns403BeforeValidation(
        self, mock_create_payments: MagicMock, mock_validate_collection: MagicMock
    ):
        self.client.force_login(self.member)

        response = self.client.post(
            self.url,
            {"amount": "50", "confirmation": True},
            content_type="application/json",
        )

        self.assertStatusCode(response, 403)
        mock_validate_collection.assert_not_called()
        mock_create_payments.assert_not_called()

    def test_post_missingConfirmation_createsNoPayment(
        self, mock_create_payments: MagicMock, mock_validate_collection: MagicMock
    ):
        response = self.client.post(
            self.url,
            {"amount": "50", "confirmation": False},
            content_type="application/json",
        )

        self.assertStatusCode(response, 400)
        mock_validate_collection.assert_not_called()
        mock_create_payments.assert_not_called()

    def test_post_disabledFeature_returns403(
        self, mock_create_payments: MagicMock, mock_validate_collection: MagicMock
    ):
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=False)

        response = self.client.post(
            self.url,
            {"amount": "50", "confirmation": True},
            content_type="application/json",
        )

        self.assertStatusCode(response, 403)
        mock_validate_collection.assert_not_called()
        mock_create_payments.assert_not_called()

    def test_post_invalidCollection_returnsErrorWithoutApplying(
        self, mock_create_payments: MagicMock, mock_validate_collection: MagicMock
    ):
        mock_validate_collection.side_effect = ValidationError(
            "Der offene Einzugsbetrag hat sich geändert. Bitte lade die Mitgliedsdaten neu."
        )

        response = self.client.post(
            self.url,
            {"amount": "50", "confirmation": True},
            content_type="application/json",
        )

        self.assertStatusCode(response, 400)
        self.assertEqual(
            [
                "Der offene Einzugsbetrag hat sich geändert. Bitte lade die Mitgliedsdaten neu."
            ],
            response.json(),
        )
        mock_create_payments.assert_not_called()
