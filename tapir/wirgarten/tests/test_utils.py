import datetime
import unittest
from unittest.mock import patch, Mock

import factory.random
from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, Client, SimpleTestCase, override_settings
from django.utils import timezone
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)

from tapir.configuration.models import TapirParameter
from tapir.utils.shortcuts import get_monday, get_next_sunday
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.tapirmail import configure_mail_module
from tapir.wirgarten.tests.factories import MemberFactory


def monday_after(reference_date: datetime.date) -> datetime.date:
    return get_monday(reference_date) + datetime.timedelta(weeks=1)


def sunday_before(reference_date: datetime.date) -> datetime.date:
    return get_next_sunday(reference_date - datetime.timedelta(days=7))


class TapirFactoryMixin:
    def factory_setup(self) -> None:
        factory.random.reseed_random(self.__class__.__name__)


@override_settings(
    # The invoice module is an env-only kill switch around the whole feature; tests exercise the
    # feature itself, so they enable the module and leave INVOICE_ENABLED as the product switch.
    INVOICE_MODULE_ENABLED=True,
    # The cron renders the PDFs in production; tests stay lazy to save time.
    INVOICE_RENDER_PDF_ON_CREATION=False,
    # This disables the ViteManifestStaticFilesStorage from the settings: with the manifest storage, collectstatic must be run before tests can work
    STORAGES={
        **settings.STORAGES,
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
    # This skips the WhiteNoise scan of all static files each time a test client starts, speeding up tests.
    WHITENOISE_AUTOREFRESH=True,
)
class TapirIntegrationTest(TapirFactoryMixin, TestCase):
    def setUp(self) -> None:
        super().setUp()
        self.factory_setup()
        self.client = Client()
        cache.clear()
        configure_mail_module()
        self.mock_get_keycloak_client = None
        self.mock_keycloak_client = None
        mock_keycloak(self)
        # Invoicing is on for every integration test: the feature is only interesting when it runs,
        # and the demo data generator produces invoices as well. A test that needs it off sets the
        # parameter itself.

        self._set_parameter(ParameterKeys.INVOICE_ENABLED, True)
        # The payment reconciliation is off by default in production; the tests turn it on so the
        # admin page and its sidebar entry are exercised.
        self._set_parameter(ParameterKeys.INVOICE_RECONCILIATION_ENABLED, True)
        # Validating what was rendered is what keeps the e-invoice honest; Mustang itself is
        # optional (docker/mustang), a missing one is reported instead of failing the test.
        self._set_parameter(ParameterKeys.INVOICE_VALIDATE_RENDERED_PDF, True)

    @staticmethod
    def _set_parameter(key: str, value) -> None:

        TapirParameter.objects.filter(key=key).update(value=str(value))

    def assertStatusCode(self, response, expected_status_code):
        if response.status_code == expected_status_code:
            return
        content = (
            response.content
            if hasattr(response, "content")
            else b"".join(response.streaming_content)
        )
        self.fail(
            f"Unexpected status code {response.status_code}, expected "
            f"{expected_status_code}, response content: {content.decode()}"
        )

    def assert_order_confirmed(self, response_content: dict):
        self.assertTrue(
            response_content["order_confirmed"],
            f"Order should be confirmed, error: {response_content["error"]}",
        )
        self.assertIsNone(response_content["error"])

    def assert_order_not_confirmed(self, response_content: dict, expected_error: str):
        self.assertFalse(
            response_content["order_confirmed"], "Order should not be confirmed"
        )
        self.assertEqual(expected_error, response_content["error"])

    def _login_as_admin(self):
        admin = MemberFactory.create(is_superuser=True)
        self.client.force_login(admin)
        return admin

    def assert_mail_event_has_been_triggered(self, mock_fire_action: Mock, key: str):
        mock_fire_action.assert_called()
        for call in mock_fire_action.mock_calls:
            trigger_data: TransactionalTriggerData = call.kwargs["trigger_data"]
            if trigger_data.key == key:
                self.assertEqual(
                    set(TransactionalTrigger.trigger_tokens.get(key, {}).values()),
                    set(trigger_data.token_data.keys()),
                    f"Token data doesn't match the tokens registered for {key}",
                )
                return

        self.fail(
            f"Expected trigger ({key}) not found in {mock_fire_action.mock_calls}"
        )


class TapirUnitTest(TapirFactoryMixin, SimpleTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.factory_setup()


def mock_timezone(test: unittest.TestCase, now: datetime.datetime) -> datetime.datetime:
    now = timezone.make_aware(now) if timezone.is_naive(now) else now

    # Patch for timezone.now()
    if not hasattr(test, "mock_now"):
        patcher_now = patch("django.utils.timezone.now")
        test.mock_now = patcher_now.start()
        test.addCleanup(patcher_now.stop)
    test.mock_now.return_value = now

    # Patch for timezone.localdate()
    if not hasattr(test, "mock_localdate"):
        patcher_localdate = patch("django.utils.timezone.localdate")
        test.mock_localdate = patcher_localdate.start()
        test.addCleanup(patcher_localdate.stop)
    test.mock_localdate.return_value = now.date()

    return now


class TapirMockKeycloakException(Exception):
    pass


def mock_keycloak(test: TapirIntegrationTest):
    patcher_keycloak = patch(
        "tapir.accounts.services.keycloak_user_manager.KeycloakUserManager.get_keycloak_client"
    )
    test.mock_get_keycloak_client = patcher_keycloak.start()
    test.addCleanup(patcher_keycloak.stop)

    test.mock_keycloak_client = Mock()
    test.mock_get_keycloak_client.return_value = test.mock_keycloak_client

    keycloak_ids = {}
    test.mock_keycloak_client.get_user_id.side_effect = lambda email: keycloak_ids.get(
        email, None
    )

    test.mock_keycloak_client.create_user.side_effect = (
        lambda data: mock_set_and_return_new_keycloak_id(
            email=data["email"], keycloak_ids=keycloak_ids
        )
    )

    test.mock_keycloak_client.delete_user.side_effect = lambda keycloak_id: delete_user(
        keycloak_id_to_delete=keycloak_id, keycloak_ids=keycloak_ids
    )


def mock_set_and_return_new_keycloak_id(email: str, keycloak_ids: dict) -> str:
    if email in keycloak_ids:
        raise TapirMockKeycloakException(
            f"This email address is already in use: {email}"
        )
    keycloak_ids[email] = f"Mock Keycloak ID for {email}"
    return keycloak_ids[email]


def delete_user(keycloak_id_to_delete: str, keycloak_ids: dict):
    found_email = None
    for email, keycloak_id in keycloak_ids.items():
        if keycloak_id == keycloak_id_to_delete:
            found_email = email
            break
    if not found_email:
        raise TapirMockKeycloakException(
            f"No email found for keycloak ID {keycloak_id_to_delete}"
        )
    del keycloak_ids[found_email]
