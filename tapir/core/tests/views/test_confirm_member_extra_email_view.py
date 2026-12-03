import datetime
from unittest.mock import ANY, MagicMock, patch

from django.contrib.messages import get_messages
from django.http import HttpResponse
from django.test import override_settings
from django.urls import resolve, reverse
from django.utils import timezone
from rest_framework import status

from tapir.configuration.models import TapirParameter
from tapir.configuration.parameter import get_parameter_value
from tapir.core.services.member_extra_email_confirmation_link_service import (
    MemberExtraEmailConfirmationLinkService,
)
from tapir.core.services.member_extra_email_registration_snapshotter import (
    MemberExtraEmailRegistrationSnapshotter,
)
from tapir.core.services.subscription_management_token_signer import (
    SubscriptionManagementTokenSigner,
)
from tapir.mail.tests.factories import MailCategoryFactory
from tapir.wirgarten.models import (
    MemberExtraEmail,
    MemberExtraEmailConfirmedLogEntry,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tapirmail import Segments
from tapir.wirgarten.tests.factories import (
    MemberFactory,
    SubscriptionFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest
from tapir.wirgarten.utils import get_today


@patch.object(MemberExtraEmailRegistrationSnapshotter, "snapshot", autospec=True)
class TestConfirmMemberExtraEmailView(TapirIntegrationTest):
    MAIN_ADDRESS_MESSAGE = "Diese Adresse ist bereits die Hauptadresse eines Mitglieds"
    OTHER_MEMBER_MESSAGE = "Diese Adresse ist bereits als zusätzliche Adresse eines anderen Mitglieds bestätigt"

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        TapirParameter.objects.filter(
            key=ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES
        ).update(value=True)

    def setUp(self):
        super().setUp()
        self.tokens = {}

    def test_get_featureIsDisabled_returns403(self, _: MagicMock):
        self._disable_feature()
        extra_email = self._create_extra_email()

        response = self.client.get(self._build_url(extra_email=extra_email))

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)

    def test_get_tokenIsInvalid_returns404(self, mock_snapshot: MagicMock):
        extra_email = self._create_extra_email()

        response = self.client.get(
            reverse(
                "core:member_extra_email_confirm",
                kwargs={"token": f"{extra_email.id}:invalid:signature"},
            )
        )

        self.assertStatusCode(response, status.HTTP_404_NOT_FOUND)
        self._assert_not_confirmed(extra_email=extra_email, mock_snapshot=mock_snapshot)

    def test_get_unconfirmedExtra_showsTheConfirmationPageWithoutConfirming(
        self, mock_snapshot: MagicMock
    ):
        extra_email = self._create_extra_email()

        response = self.client.get(self._build_url(extra_email=extra_email))

        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTemplateUsed(response, "core/member_extra_email_confirm.html")
        self._assert_not_confirmed(extra_email=extra_email, mock_snapshot=mock_snapshot)

    def test_get_extraIsAlreadyConfirmed_redirectsToTheConfirmedPage(
        self, _: MagicMock
    ):
        extra_email = self._create_extra_email(confirmed_on=timezone.now())

        response = self.client.get(self._build_url(extra_email=extra_email))

        self._assert_redirects_to_confirmed_page(
            response=response, extra_email=extra_email
        )

    @patch.object(
        MemberExtraEmailConfirmationLinkService,
        "is_token_expired",
        autospec=True,
        return_value=True,
    )
    def test_get_linkIsExpiredAndExtraIsUnconfirmed_showsTheExpiredPageWithoutConfirming(
        self, _: MagicMock, mock_snapshot: MagicMock
    ):
        extra_email = self._create_extra_email()

        response = self.client.get(self._build_url(extra_email=extra_email))

        self._assert_shows_expired_page(response=response, is_confirmed=False)
        self._assert_not_confirmed(extra_email=extra_email, mock_snapshot=mock_snapshot)

    @patch.object(
        MemberExtraEmailConfirmationLinkService,
        "is_token_expired",
        autospec=True,
        return_value=True,
    )
    def test_get_linkIsExpiredAndExtraIsConfirmed_showsTheExpiredPage(
        self, _: MagicMock, __: MagicMock
    ):
        extra_email = self._create_extra_email(confirmed_on=timezone.now())

        response = self.client.get(self._build_url(extra_email=extra_email))

        self._assert_shows_expired_page(response=response, is_confirmed=True)

    def test_get_addressIsAMainAddress_showsTheRefusal(self, mock_snapshot: MagicMock):
        MemberFactory.create(email="main@example.com")
        extra_email = self._create_extra_email(email="main@example.com")

        response = self.client.get(self._build_url(extra_email=extra_email))

        self._assert_refused(
            response=response,
            message=self.MAIN_ADDRESS_MESSAGE,
            extra_email=extra_email,
            mock_snapshot=mock_snapshot,
        )

    def test_post_featureIsDisabled_returns403(self, mock_snapshot: MagicMock):
        self._disable_feature()
        extra_email = self._create_extra_email()

        response = self.client.post(self._build_url(extra_email=extra_email))

        self.assertStatusCode(response, status.HTTP_403_FORBIDDEN)
        self._assert_not_confirmed(extra_email=extra_email, mock_snapshot=mock_snapshot)

    def test_post_default_confirmsSnapshotsAndCreatesLogEntry(
        self, mock_snapshot: MagicMock
    ):
        extra_email = self._create_extra_email()
        self.client.logout()

        response = self.client.post(self._build_url(extra_email=extra_email))

        self._assert_redirects_to_management_page(
            response=response,
            extra_email=extra_email,
            message=f"Die Adresse extra@example.com ist bestätigt und bekommt ab jetzt alle Mails, die an {extra_email.member.email} von {get_parameter_value(key=ParameterKeys.SITE_NAME, cache={})} versendet werden.",
        )
        extra_email.refresh_from_db()
        self.assertIsNotNone(extra_email.confirmed_on)
        log_entry = MemberExtraEmailConfirmedLogEntry.objects.get()
        self.assertEqual("extra@example.com", log_entry.email)
        self.assertIsNone(log_entry.actor)
        self.assertEqual(extra_email.member_id, log_entry.user_id)
        mock_snapshot.assert_called_once_with(extra_email=extra_email, cache=ANY)

    @override_settings(MAILING_LISTS_ENABLED=True)
    def test_post_extraDoesNotReceiveDirectMails_confirmsWithoutSnapshot(
        self, mock_snapshot: MagicMock
    ):
        extra_email = self._create_extra_email(receives_direct_mails=False)
        MailCategoryFactory.create()

        response = self.client.post(self._build_url(extra_email=extra_email))

        self._assert_redirects_to_management_page(
            response=response,
            extra_email=extra_email,
            message="Die Adresse extra@example.com ist bestätigt. Wähle hier die Mailinglisten, die sie bekommen soll.",
        )
        extra_email.refresh_from_db()
        self.assertIsNotNone(extra_email.confirmed_on)
        mock_snapshot.assert_not_called()

    @override_settings(MAILING_LISTS_ENABLED=True)
    def test_post_bothMailingListsAndMailCategoriesEnabled_confirmationMessageShowsBoth(
        self, mock_snapshot: MagicMock
    ):
        extra_email = self._create_extra_email(receives_direct_mails=False)
        SubscriptionFactory.create(
            member=extra_email.member,
            period__start_date=get_today() - datetime.timedelta(days=1),
        )
        MailCategoryFactory.create(dynamic_segment_name=Segments.ALL_USERS)

        response = self.client.post(self._build_url(extra_email=extra_email))

        self._assert_redirects_to_management_page(
            response=response,
            extra_email=extra_email,
            message="Die Adresse extra@example.com ist bestätigt. Wähle hier die Mail-Kategorien und Mailinglisten, die sie bekommen soll.",
        )
        extra_email.refresh_from_db()
        self.assertIsNotNone(extra_email.confirmed_on)
        mock_snapshot.assert_not_called()

    @override_settings(MAILING_LISTS_ENABLED=False)
    def test_post_onlyMailCategoriesEnabled_confirmationMessageShowsOnlyMailCategories(
        self, mock_snapshot: MagicMock
    ):
        extra_email = self._create_extra_email(receives_direct_mails=False)
        SubscriptionFactory.create(
            member=extra_email.member,
            period__start_date=get_today() - datetime.timedelta(days=1),
        )
        MailCategoryFactory.create(dynamic_segment_name=Segments.ALL_USERS)

        response = self.client.post(self._build_url(extra_email=extra_email))

        self._assert_redirects_to_management_page(
            response=response,
            extra_email=extra_email,
            message="Die Adresse extra@example.com ist bestätigt. Wähle hier die Mail-Kategorien, die sie bekommen soll.",
        )
        extra_email.refresh_from_db()
        self.assertIsNotNone(extra_email.confirmed_on)
        mock_snapshot.assert_not_called()

    def test_post_extraIsAlreadyConfirmed_changesNothing(
        self, mock_snapshot: MagicMock
    ):
        confirmed_on = timezone.now()
        extra_email = self._create_extra_email(confirmed_on=confirmed_on)

        response = self.client.post(self._build_url(extra_email=extra_email))

        self._assert_redirects_to_confirmed_page(
            response=response, extra_email=extra_email
        )
        extra_email.refresh_from_db()
        self.assertEqual(confirmed_on, extra_email.confirmed_on)
        self.assertFalse(MemberExtraEmailConfirmedLogEntry.objects.exists())
        mock_snapshot.assert_not_called()

    @patch.object(
        MemberExtraEmailConfirmationLinkService,
        "is_token_expired",
        autospec=True,
        return_value=True,
    )
    def test_post_linkIsExpired_showsTheExpiredPageWithoutConfirming(
        self, _: MagicMock, mock_snapshot: MagicMock
    ):
        extra_email = self._create_extra_email()

        response = self.client.post(self._build_url(extra_email=extra_email))

        self._assert_shows_expired_page(response=response, is_confirmed=False)
        self._assert_not_confirmed(extra_email=extra_email, mock_snapshot=mock_snapshot)

    def test_post_addressIsAMainAddress_refusesConfirmation(
        self, mock_snapshot: MagicMock
    ):
        MemberFactory.create(email="main@example.com")
        extra_email = self._create_extra_email(email="main@example.com")

        response = self.client.post(self._build_url(extra_email=extra_email))

        self._assert_refused(
            response=response,
            message=self.MAIN_ADDRESS_MESSAGE,
            extra_email=extra_email,
            mock_snapshot=mock_snapshot,
        )

    def test_post_addressIsConfirmedForAnotherMember_refusesConfirmation(
        self, mock_snapshot: MagicMock
    ):
        self._create_extra_email(
            email="shared@example.com", confirmed_on=timezone.now()
        )
        extra_email = self._create_extra_email(email="shared@example.com")

        response = self.client.post(self._build_url(extra_email=extra_email))

        self._assert_refused(
            response=response,
            message=self.OTHER_MEMBER_MESSAGE,
            extra_email=extra_email,
            mock_snapshot=mock_snapshot,
        )

    @staticmethod
    def _disable_feature():
        TapirParameter.objects.filter(
            key=ParameterKeys.ENABLE_EXTRA_MAIL_ADDRESSES
        ).update(value=False)

    @staticmethod
    def _create_extra_email(
        email: str = "extra@example.com",
        confirmed_on: datetime.datetime | None = None,
        receives_direct_mails: bool = True,
    ) -> MemberExtraEmail:
        return MemberExtraEmail.objects.create(
            member=MemberFactory.create(),
            email=email,
            confirmed_on=confirmed_on,
            receives_direct_mails=receives_direct_mails,
        )

    def _build_url(self, extra_email: MemberExtraEmail) -> str:
        return reverse(
            "core:member_extra_email_confirm",
            kwargs={"token": self._get_token(extra_email=extra_email)},
        )

    def _get_token(self, extra_email: MemberExtraEmail) -> str:
        # The token contains a timestamp: build it once per address so that the
        # redirect URL can be compared with the URL the test requested.
        if extra_email.id not in self.tokens:
            self.tokens[extra_email.id] = (
                MemberExtraEmailConfirmationLinkService.build_token(extra_email)
            )
        return self.tokens[extra_email.id]

    def _assert_redirects_to_confirmed_page(
        self, response: HttpResponse, extra_email: MemberExtraEmail
    ):
        self.assertRedirects(
            response,
            expected_url=reverse(
                "core:member_extra_email_confirmed",
                kwargs={"token": self._get_token(extra_email=extra_email)},
            ),
        )

    def _assert_redirects_to_management_page(
        self, response: HttpResponse, extra_email: MemberExtraEmail, message: str
    ):
        self.assertStatusCode(response, status.HTTP_302_FOUND)
        match = resolve(response.url)
        self.assertEqual("core:subscription_management", match.view_name)
        self.assertEqual(
            extra_email.email,
            SubscriptionManagementTokenSigner.get_address(token=match.kwargs["token"]),
        )
        self.assertEqual(
            [message],
            [str(stored) for stored in get_messages(response.wsgi_request)],
        )

    def _assert_refused(
        self,
        response: HttpResponse,
        message: str,
        extra_email: MemberExtraEmail,
        mock_snapshot: MagicMock,
    ):
        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTemplateUsed(
            response, "core/member_extra_email_confirmation_refused.html"
        )
        self.assertContains(response, message)
        self._assert_not_confirmed(extra_email=extra_email, mock_snapshot=mock_snapshot)

    def _assert_shows_expired_page(self, response: HttpResponse, is_confirmed: bool):
        self.assertStatusCode(response, status.HTTP_200_OK)
        self.assertTemplateUsed(
            response, "core/member_extra_email_confirmation_link_expired.html"
        )
        self.assertEqual(is_confirmed, response.context["is_confirmed"])

    def _assert_not_confirmed(
        self, extra_email: MemberExtraEmail, mock_snapshot: MagicMock
    ):
        extra_email.refresh_from_db()
        self.assertIsNone(extra_email.confirmed_on)
        self.assertFalse(MemberExtraEmailConfirmedLogEntry.objects.exists())
        mock_snapshot.assert_not_called()
