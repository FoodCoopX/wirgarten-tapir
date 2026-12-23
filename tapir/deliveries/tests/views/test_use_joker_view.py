import datetime
from unittest.mock import patch, Mock, ANY

from django.urls import reverse
from rest_framework import status
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)

from tapir.configuration.models import TapirParameter
from tapir.deliveries.config import JOKER_TERM_PAUSE
from tapir.deliveries.models import Joker, JokerUsedLogEntry
from tapir.deliveries.services.joker_management_service import JokerManagementService
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tests import factories
from tapir.wirgarten.tests.factories import MemberFactory
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone


class TestUseJokerView(TapirIntegrationTest):
    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)

    def setUp(self) -> None:
        super().setUp()
        mock_timezone(self, factories.NOW)

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    @patch.object(JokerManagementService, "can_joker_be_used_in_week", autospec=True)
    def test_useJokerView_tryToUseJokerOfAnotherMember_returns403(
        self, mock_can_joker_be_used_in_week: Mock, mock_fire_action: Mock
    ):
        user = MemberFactory.create()
        other_member = MemberFactory.create()
        self.client.force_login(user)

        response = self.client.post(
            f"{reverse('deliveries:use_joker')}?member_id={other_member.id}&date=2024-07-23"
        )

        self.assertEqual(status.HTTP_403_FORBIDDEN, response.status_code)
        self.assertFalse(Joker.objects.exists())
        mock_can_joker_be_used_in_week.assert_not_called()
        mock_fire_action.assert_not_called()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    @patch.object(JokerManagementService, "can_joker_be_used_in_week", autospec=True)
    def test_useJokerView_useJokerOfAnotherMemberAsAdmin_jokerCreated(
        self, mock_can_joker_be_used_in_week: Mock, mock_fire_action: Mock
    ):
        user = MemberFactory.create(is_superuser=True)
        other_member = MemberFactory.create()
        self.client.force_login(user)
        mock_can_joker_be_used_in_week.return_value = True

        response = self.client.post(
            f"{reverse('deliveries:use_joker')}?member_id={other_member.id}&date=2024-07-23"
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual(1, Joker.objects.count())
        date = datetime.date(year=2024, month=7, day=23)
        mock_can_joker_be_used_in_week.assert_called_once_with(
            other_member, date, cache=ANY
        )
        mock_fire_action.assert_called_once_with(
            TransactionalTriggerData(
                key="deliveries.joker_used",
                recipient_id_in_base_queryset=other_member.id,
                token_data={"joker_date": "23.07.2024"},
            ),
        )

        self.assertEqual(1, JokerUsedLogEntry.objects.count())
        log_entry = JokerUsedLogEntry.objects.get()
        self.assertEqual(other_member.email, log_entry.user.email)
        self.assertEqual(user.email, log_entry.actor.email)
        self.assertEqual(date, log_entry.date)

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    @patch.object(JokerManagementService, "can_joker_be_used_in_week", autospec=True)
    def test_useJokerView_useOwnJokerAsNormalMember_jokerCreated(
        self, mock_can_joker_be_used_in_week: Mock, mock_fire_action: Mock
    ):
        user = MemberFactory.create(is_superuser=False)
        self.client.force_login(user)
        mock_can_joker_be_used_in_week.return_value = True

        response = self.client.post(
            f"{reverse('deliveries:use_joker')}?member_id={user.id}&date=2024-07-23"
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual(1, Joker.objects.count())
        joker = Joker.objects.get()
        self.assertEqual(user, joker.member)
        date = datetime.date(year=2024, month=7, day=23)
        self.assertEqual(date, joker.date)
        mock_can_joker_be_used_in_week.assert_called_once_with(user, date, cache=ANY)
        mock_fire_action.assert_called_once_with(
            TransactionalTriggerData(
                key="deliveries.joker_used",
                recipient_id_in_base_queryset=user.id,
                token_data={"joker_date": "23.07.2024"},
            ),
        )

        self.assertEqual(1, JokerUsedLogEntry.objects.count())
        log_entry = JokerUsedLogEntry.objects.get()
        self.assertEqual(user.email, log_entry.user.email)
        self.assertEqual(user.email, log_entry.actor.email)
        self.assertEqual(date, log_entry.date)

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    @patch.object(JokerManagementService, "can_joker_be_used_in_week", autospec=True)
    def test_useJokerView_notAllowedToUseJoker_returns403(
        self, mock_can_joker_be_used_in_week: Mock, mock_fire_action: Mock
    ):
        user = MemberFactory.create(is_superuser=False)
        self.client.force_login(user)
        mock_can_joker_be_used_in_week.return_value = False

        response = self.client.post(
            f"{reverse('deliveries:use_joker')}?member_id={user.id}&date=2024-07-23"
        )

        self.assertEqual(status.HTTP_403_FORBIDDEN, response.status_code)
        self.assertFalse(Joker.objects.exists())
        date = datetime.date(year=2024, month=7, day=23)
        mock_can_joker_be_used_in_week.assert_called_once_with(user, date, cache=ANY)
        mock_fire_action.assert_not_called()

    @patch.object(JokerManagementService, "can_joker_be_used_in_week", autospec=True)
    def test_useJokerView_notAllowedToUseJokerWithTermPause_errorSaysPause(
        self, mock_can_joker_be_used_in_week: Mock
    ):
        self._set_parameter(ParameterKeys.JOKERS_TERM, JOKER_TERM_PAUSE)
        user = MemberFactory.create(is_superuser=False)
        self.client.force_login(user)
        mock_can_joker_be_used_in_week.return_value = False

        response = self.client.post(
            f"{reverse('deliveries:use_joker')}?member_id={user.id}&date=2024-07-23"
        )

        self.assertEqual(status.HTTP_403_FORBIDDEN, response.status_code)
        self.assertEqual(
            "Pause ist an diesem Liefertag nicht möglich.", response.json()
        )

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    @patch.object(JokerManagementService, "can_joker_be_used_in_week", autospec=True)
    def test_useJokerView_jokerFeatureDisabled_returns403(
        self, mock_can_joker_be_used_in_week: Mock, mock_fire_action: Mock
    ):
        TapirParameter.objects.filter(key=ParameterKeys.JOKERS_ENABLED).update(
            value="False"
        )

        user = MemberFactory.create(is_superuser=True)
        other_member = MemberFactory.create()
        self.client.force_login(user)
        mock_can_joker_be_used_in_week.return_value = True

        response = self.client.post(
            f"{reverse('deliveries:use_joker')}?member_id={other_member.id}&date=2024-07-23"
        )

        self.assertEqual(status.HTTP_403_FORBIDDEN, response.status_code)
        self.assertEqual(0, Joker.objects.count())
        mock_can_joker_be_used_in_week.assert_not_called()
        mock_fire_action.assert_not_called()
