import datetime
import json
from decimal import Decimal
from typing import Any
from unittest.mock import patch, Mock, MagicMock

from django.urls import reverse
from keycloak import KeycloakPutError
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
)

from tapir.accounts.services.email_verification_service import EmailVerificationService
from tapir.accounts.services.keycloak_user_delete_service import (
    KeycloakUserDeleteService,
)
from tapir.associations.mail_tokens import ASSOCIATION_DEPOSIT_AGREED_AMOUNT_TOKEN
from tapir.associations.models import (
    AssociationMembership,
    AssociationDepositTransaction,
)
from tapir.associations.tests.factories import AssociationMembershipTypeFactory
from tapir.bestell_wizard.services.questionnaire_source_service import (
    QuestionnaireSourceService,
)
from tapir.configuration.models import TapirParameter
from tapir.core.config import (
    LEGAL_STATUS_COMPANY,
    LEGAL_STATUS_ASSOCIATION,
    LEGAL_STATUS_COOPERATIVE,
)
from tapir.payments.config import PAYMENT_TYPE_ASSOCIATION_DEPOSIT
from tapir.payments.models import MemberPaymentRhythm
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.subscriptions.config import (
    SOLIDARITY_MODE_NEGATIVE_ALLOWED_IF_ENOUGH_POSITIVE,
)
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.wirgarten.constants import WEEKLY
from tapir.wirgarten.mail_events import Events
from tapir.core.services.member_extra_email_address_releaser import (
    MemberExtraEmailAddressReleaser,
)
from tapir.wirgarten.models import (
    Member,
    Payment,
    Subscription,
    CoopShareTransaction,
    WaitingListEntry,
    ProductCapacity,
    WaitingListProductWish,
    WaitingListPickupLocationWish,
    PickupLocation,
    MemberPickupLocation,
    GrowingPeriod,
    QuestionaireTrafficSourceOption,
    QuestionaireTrafficSourceResponse,
    OrderFeedback,
    PickupLocationOpeningTime,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.parameters import ParameterDefinitions
from tapir.wirgarten.tapirmail import configure_mail_module
from tapir.wirgarten.tests.factories import (
    ProductFactory,
    PickupLocationFactory,
    GrowingPeriodFactory,
    ProductPriceFactory,
    ProductCapacityFactory,
    PickupLocationCapabilityFactory,
    MemberPickupLocationFactory,
)
from tapir.wirgarten.tests.test_utils import TapirIntegrationTest, mock_timezone
from tapir.wirgarten.triggers.onboarding_trigger import OnboardingTrigger


class TestBestellWizardConfirmOrderApiViewPost(TapirIntegrationTest):
    CONTRACT_START_DATE = datetime.date(year=2027, month=6, day=28)
    CONTRACT_START_DATE_FUTURE = datetime.date(year=2028, month=1, day=3)

    @classmethod
    def setUpTestData(cls):
        ParameterDefinitions().import_definitions(bulk_create=True)
        configure_mail_module()

        cls.product_1, cls.product_2, cls.product_3 = ProductFactory.create_batch(
            size=3, type__delivery_cycle=WEEKLY[0]
        )
        cls.product_3.type.single_subscription_only = True
        cls.product_3.type.save()

        (
            cls.pickup_location_1,
            cls.pickup_location_2,
            cls.pickup_location_3,
            cls.pickup_location_4,
        ) = PickupLocationFactory.create_batch(size=4)

        ProductPriceFactory.create(product=cls.product_1, size=1)
        ProductPriceFactory.create(product=cls.product_2, size=1.6)
        cls.growing_period = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2027, month=1, day=1),
        )
        cls.growing_period_future = GrowingPeriodFactory.create(
            start_date=datetime.date(year=2028, month=1, day=1),
        )
        for growing_period in [cls.growing_period, cls.growing_period_future]:
            ProductCapacityFactory.create(
                product_type=cls.product_1.type, period=growing_period, capacity=10
            )
            ProductCapacityFactory.create(
                product_type=cls.product_2.type, period=growing_period, capacity=10
            )
        # Making sure the source objects are created in the DB
        QuestionnaireSourceService.get_questionnaire_source_choices(cache={})

    def setUp(self) -> None:
        super().setUp()
        self.now = mock_timezone(self, datetime.datetime(year=2027, month=6, day=27))

    @patch.object(EmailVerificationService, "send_verification_email", autospec=True)
    @patch.object(OnboardingTrigger, "on_subscription_updated", autospec=True)
    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_orderIsValid_memberAndContractGetCreated(
        self,
        mock_fire_action: Mock,
        mock_on_subscription_updated: Mock,
        mock_send_verification_email: Mock,
    ):
        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(
                self.build_valid_post_data_for_an_order_without_waiting_list()
            ),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assert_order_confirmed(response_content)

        self.assert_order_applied_correctly(
            mock_fire_action, is_student=False, growing_period=self.growing_period
        )
        self.assertFalse(WaitingListEntry.objects.exists())
        member = Member.objects.get()
        self.assert_solidarity_contribution_created_correctly(
            member_id=member.id,
            amount_as_string="12.70",
            growing_period=self.growing_period,
        )

        mock_fire_action.assert_called_once()
        self.assert_mail_event_has_been_triggered(
            mock_fire_action=mock_fire_action,
            key=Events.REGISTER_MEMBERSHIP_AND_SUBSCRIPTION,
        )
        self.assertEqual(2, mock_on_subscription_updated.call_count)
        mock_send_verification_email.assert_called_once_with(user=member, actor=member)

    @patch.object(MemberExtraEmailAddressReleaser, "release_address", autospec=True)
    @patch.object(EmailVerificationService, "send_verification_email", autospec=True)
    @patch.object(OnboardingTrigger, "on_subscription_updated", autospec=True)
    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_orderIsValid_releasesTheAddressFromExtraEmails(
        self,
        _: Mock,
        __: Mock,
        ___: Mock,
        mock_release_address: Mock,
    ):
        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(
                self.build_valid_post_data_for_an_order_without_waiting_list()
            ),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assert_order_confirmed(response.json())
        mock_release_address.assert_called_once_with(
            address="john@doe.de", actor=Member.objects.get()
        )

    def test_post_requestDataIsInvalid_returns400(self):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        del data["sepa_allowed"]

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 400)
        self.assertFalse(Member.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assertFalse(SolidarityContribution.objects.exists())

    def test_post_orderValidationFails_returnOrderNotConfirmedAndDontCreateMember(self):
        ProductCapacity.objects.filter(product_type=self.product_2.type).update(
            capacity=2
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(
                self.build_valid_post_data_for_an_order_without_waiting_list()
            ),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertIn(
            "Folgende Produkt-Typen haben nicht genug Kapazität für diese Bestellung:",
            response_content["error"],
        )
        self.assertFalse(Member.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assertFalse(SolidarityContribution.objects.exists())

    def test_post_memberDataValidationFails_returnOrderNotConfirmedAndDontCreateMember(
        self,
    ):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["personal_data"]["iban"] = "invalid_iban"

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertIn(
            "IBAN",
            response_content["error"],
        )
        self.assertFalse(Member.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assertFalse(SolidarityContribution.objects.exists())

    def test_post_waitingListValidationFails_returnsOrderNotConfirmedAndDontCreateWaitingListEntry(
        self,
    ):
        data = self.build_valid_post_data_for_a_waiting_list_entry()
        data["number_of_coop_shares"] = 1  # default minimum is 2

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertEqual(
            "The given number of coop shares is less than the required minimum.",
            response_content["error"],
        )
        self.assertFalse(Member.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assertFalse(SolidarityContribution.objects.exists())

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_waitingListEntryIsValid_createsEntry(self, mock_fire_action: Mock):
        data = self.build_valid_post_data_for_a_waiting_list_entry()

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            f"Order should have been confirmed, error: {response_content["error"]}",
        )
        self.assertFalse(Member.objects.exists())

        waiting_list_entry = self.assert_waiting_list_entry_is_correct(
            shopping_cart_waiting_list=data["shopping_cart_waiting_list"],
            pickup_location_wishes=[
                self.pickup_location_1,
                self.pickup_location_2,
                self.pickup_location_4,
            ],
            mock_fire_action=mock_fire_action,
        )
        self.assertEqual(2, waiting_list_entry.number_of_coop_shares)
        self.assertIsNone(waiting_list_entry.member_id)
        self.assert_personal_data_is_valid_waiting_list(waiting_list_entry)
        self.assertFalse(SolidarityContribution.objects.exists())

        mock_fire_action.assert_called_once()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_waitingListEntryWithFeedback_feedbackGetsLinkedToWaitingListEntry(
        self, mock_fire_action: Mock
    ):
        feedback_text = "Would love to join as soon as there's capacity!"
        data = self.build_valid_post_data_for_a_waiting_list_entry()
        data["feedback"] = feedback_text

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            f"Order should have been confirmed, error: {response_content['error']}",
        )
        self.assertFalse(Member.objects.exists())
        self.assertEqual(1, WaitingListEntry.objects.count())
        self.assertEqual(1, OrderFeedback.objects.count())

        feedback = OrderFeedback.objects.get()
        self.assertEqual(feedback_text, feedback.feedback_text)
        self.assertIsNone(feedback.member)
        self.assertEqual(WaitingListEntry.objects.get(), feedback.waiting_list_entry)

    def test_post_createNewMemberWithWaitingListEntryButWaitingListEntryIsInvalid_nothingCreated(
        self,
    ):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["shopping_cart_waiting_list"][
            self.product_3.id
        ] = 2  # This product has single_subscription_only = True

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(
            response_content["order_confirmed"],
        )
        self.assertEqual(
            "Single subscription product ordered more than once",
            response_content["error"],
        )
        self.assertFalse(Member.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assertFalse(SolidarityContribution.objects.exists())

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_createNewMemberWithOrderAndWaitingListEntry_memberAndWaitingListEntryCreated(
        self, mock_fire_action: Mock
    ):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["shopping_cart_waiting_list"][self.product_3.id] = 1

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            f"The order should have been confirmed, error: {response_content['error']}",
        )

        member = self.assert_order_applied_correctly(
            mock_fire_action, is_student=False, growing_period=self.growing_period
        )
        waiting_list_entry = self.assert_waiting_list_entry_is_correct(
            shopping_cart_waiting_list=data["shopping_cart_waiting_list"],
            pickup_location_wishes=[],
            mock_fire_action=mock_fire_action,
        )
        self.assertEqual(2, mock_fire_action.call_count)

        self.assertEqual(0, waiting_list_entry.number_of_coop_shares)
        self.assertEqual(member.id, waiting_list_entry.member_id)

        self.assert_solidarity_contribution_created_correctly(
            member_id=Member.objects.get().id,
            amount_as_string="12.70",
            growing_period=self.growing_period,
        )

    def test_post_requiredShareOnWaitingList_createsOrderForAvailableShare(self):
        self._set_parameter(
            key=ParameterKeys.BESTELLWIZARD_COMBINE_SHARE_SELECTION, value=True
        )
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        product_type = self.product_1.type
        product_type.must_be_subscribed_to = True
        product_type.save(update_fields=["must_be_subscribed_to"])
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["association_membership_type_id"] = (
            AssociationMembershipTypeFactory.create().id
        )
        data["shopping_cart_waiting_list"][self.product_1.id] = data[
            "shopping_cart_order"
        ].pop(self.product_1.id)

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assert_order_confirmed(response.json())
        self.assertEqual(self.product_2, Subscription.objects.get().product)
        entry = WaitingListEntry.objects.get()
        self.assertEqual(self.product_1, entry.product_wishes.get().product)
        self.assertIsNone(entry.desired_start_date)

    def test_post_requiredShareNotCoveredByCombinedSelection_rejectsOrder(self):
        product_type = self.product_1.type
        product_type.must_be_subscribed_to = True
        product_type.save(update_fields=["must_be_subscribed_to"])
        membership_type = AssociationMembershipTypeFactory.create()
        for enabled, legal_status, waitlisted in (
            (False, LEGAL_STATUS_ASSOCIATION, True),
            (True, LEGAL_STATUS_COOPERATIVE, True),
            (True, LEGAL_STATUS_ASSOCIATION, False),
        ):
            with self.subTest(
                enabled=enabled, legal_status=legal_status, waitlisted=waitlisted
            ):
                self._set_parameter(
                    key=ParameterKeys.BESTELLWIZARD_COMBINE_SHARE_SELECTION,
                    value=enabled,
                )
                self._set_parameter(
                    key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=legal_status
                )
                data = self.build_valid_post_data_for_an_order_without_waiting_list()
                quantity = data["shopping_cart_order"].pop(self.product_1.id)
                if waitlisted:
                    data["shopping_cart_waiting_list"][self.product_1.id] = quantity
                data["association_membership_type_id"] = membership_type.id

                response = self.client.post(
                    reverse("bestell_wizard:bestell_wizard_confirm_order"),
                    data=json.dumps(data),
                    content_type="application/json",
                )

                self.assertStatusCode(response, 200)
                self.assert_order_not_confirmed(
                    response.json(), "Manche Pflichtprodukte fehlen in der Bestellung"
                )
                self.assertFalse(Subscription.objects.exists())

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_waitingListEntryAndBecomeMemberNow_createsEntryAndCreatesMember(
        self, mock_fire_action: Mock
    ):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["shopping_cart_waiting_list"] = data["shopping_cart_order"]
        data["shopping_cart_order"] = {}
        data["become_member_now"] = True
        data["pickup_location_ids"] = [
            self.pickup_location_1.id,
            self.pickup_location_2.id,
            self.pickup_location_4.id,
        ]

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            f"Order should have been confirmed, error: {response_content["error"]}",
        )

        self.assertEqual(1, Member.objects.count())
        member = Member.objects.get()
        self.assert_personal_data_is_valid_member(member)

        self.assertEqual(1, CoopShareTransaction.objects.count())
        coop_share_transaction = CoopShareTransaction.objects.get()
        self.assertEqual(member, coop_share_transaction.member)
        self.assertEqual(2, coop_share_transaction.quantity)

        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(MemberPickupLocation.objects.exists())

        self.assertEqual(2, mock_fire_action.call_count)
        self.assert_mail_event_has_been_triggered(
            mock_fire_action, key=Events.REGISTER_MEMBERSHIP_ONLY
        )

        waiting_list_entry = self.assert_waiting_list_entry_is_correct(
            shopping_cart_waiting_list=data["shopping_cart_waiting_list"],
            pickup_location_wishes=[
                self.pickup_location_1,
                self.pickup_location_2,
                self.pickup_location_4,
            ],
            mock_fire_action=mock_fire_action,
        )
        self.assertEqual(0, waiting_list_entry.number_of_coop_shares)
        self.assertEqual(member.id, waiting_list_entry.member_id)
        self.assert_solidarity_contribution_created_correctly(
            member_id=member.id,
            amount_as_string="12.70",
            growing_period=self.growing_period,
        )

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_investingMember_createsMember(self, mock_fire_action: Mock):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["shopping_cart_order"] = {}
        data["become_member_now"] = True
        data["pickup_location_ids"] = []

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            f"Order should have been confirmed, error: {response_content["error"]}",
        )

        self.assertEqual(1, Member.objects.count())
        member = Member.objects.get()
        self.assert_personal_data_is_valid_member(member)

        self.assertEqual(1, CoopShareTransaction.objects.count())
        coop_share_transaction = CoopShareTransaction.objects.get()
        self.assertEqual(member, coop_share_transaction.member)
        self.assertEqual(2, coop_share_transaction.quantity)

        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(MemberPickupLocation.objects.exists())

        mock_fire_action.assert_called_once()
        self.assert_mail_event_has_been_triggered(
            mock_fire_action, key=Events.REGISTER_MEMBERSHIP_ONLY
        )
        self.assert_solidarity_contribution_created_correctly(
            member_id=member.id,
            amount_as_string="12.70",
            growing_period=self.growing_period,
        )

        self.assertFalse(WaitingListEntry.objects.exists())

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_investingMemberPaysInInstalments_createsOnePaymentPerInstalment(
        self, _: Mock
    ):
        self._set_parameter(
            key=ParameterKeys.COOP_SHARES_INSTALMENTS_ENABLED, value=True
        )
        self._set_parameter(key=ParameterKeys.COOP_SHARES_INSTALMENT_AMOUNT, value=20)
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["shopping_cart_order"] = {}
        data["become_member_now"] = True
        data["pickup_location_ids"] = []
        data["pay_coop_shares_in_instalments"] = True

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assert_order_confirmed(response.json())
        coop_share_transaction = CoopShareTransaction.objects.get()
        payments = list(coop_share_transaction.payments.order_by("instalment_number"))
        self.assertEqual([1, 2, 3, 4, 5], [p.instalment_number for p in payments])
        for payment in payments:
            self.assertEqual(Decimal(20), payment.amount)

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_payInInstalmentsWithMoreThanTheMinimumOfShares_orderNotConfirmed(
        self, _: Mock
    ):
        self._set_parameter(
            key=ParameterKeys.COOP_SHARES_INSTALMENTS_ENABLED, value=True
        )
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["number_of_coop_shares"] = 3
        data["pay_coop_shares_in_instalments"] = True

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertIn("Ratenzahlung", response_content["error"])
        self.assertFalse(Member.objects.exists())

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_investingMemberWithoutCurrentGrowingPeriod_solidarityContributionStartsAtMembershipStart(
        self, mock_fire_action: Mock
    ):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["shopping_cart_order"] = {}
        data["become_member_now"] = True
        data["pickup_location_ids"] = []
        TapirParameter.objects.filter(
            key=ParameterKeys.ENABLE_GROWING_PERIOD_CHOICE_DAYS_BEFORE
        ).update(value=300)
        data["growing_period_id"] = self.growing_period_future.id
        self.growing_period.delete()

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            f"Order should have been confirmed, error: {response_content["error"]}",
        )

        self.assertEqual(1, Member.objects.count())
        member = Member.objects.get()
        self.assert_personal_data_is_valid_member(member)

        self.assertEqual(1, CoopShareTransaction.objects.count())
        coop_share_transaction = CoopShareTransaction.objects.get()
        self.assertEqual(member, coop_share_transaction.member)
        self.assertEqual(2, coop_share_transaction.quantity)

        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(MemberPickupLocation.objects.exists())

        mock_fire_action.assert_called_once()
        self.assert_mail_event_has_been_triggered(
            mock_fire_action, key=Events.REGISTER_MEMBERSHIP_ONLY
        )
        self.assert_solidarity_contribution_created_correctly(
            member_id=member.id,
            amount_as_string="12.70",
            growing_period=self.growing_period,
        )

        self.assertFalse(WaitingListEntry.objects.exists())

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_investingMemberWithSolidarityContribution_cancellationPolicyIsRequired(
        self, mock_fire_action: Mock
    ):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["shopping_cart_order"] = {}
        data["become_member_now"] = True
        data["pickup_location_ids"] = []
        data["cancellation_policy_read"] = False

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertIn(
            "Die Widerrufsbelehrung muss akzeptiert sein",
            response_content["error"],
        )
        self.assertFalse(Member.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assertFalse(SolidarityContribution.objects.exists())
        mock_fire_action.assert_not_called()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_investingMemberWithoutSolidarityContribution_cancellationPolicyNotRequired(
        self, mock_fire_action: Mock
    ):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["shopping_cart_order"] = {}
        data["become_member_now"] = True
        data["pickup_location_ids"] = []
        data["cancellation_policy_read"] = False
        data["solidarity_contribution"] = 0

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            f"Order should have been confirmed, error: {response_content["error"]}",
        )

        self.assertEqual(1, Member.objects.count())
        member = Member.objects.get()
        self.assert_personal_data_is_valid_member(member)

        self.assertEqual(1, CoopShareTransaction.objects.count())
        coop_share_transaction = CoopShareTransaction.objects.get()
        self.assertEqual(member, coop_share_transaction.member)
        self.assertEqual(2, coop_share_transaction.quantity)

        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(MemberPickupLocation.objects.exists())

        mock_fire_action.assert_called_once()
        self.assert_mail_event_has_been_triggered(
            mock_fire_action, key=Events.REGISTER_MEMBERSHIP_ONLY
        )
        self.assertFalse(SolidarityContribution.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_orderingAsStudent_noCoopShareCreated(self, mock_fire_action: Mock):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["student_status_enabled"] = True
        data["number_of_coop_shares"] = 0
        data["statute_accepted"] = False

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            f"Order not confirmed because, error: {response_content['error']}",
        )

        self.assert_order_applied_correctly(
            mock_fire_action, is_student=True, growing_period=self.growing_period
        )
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assert_solidarity_contribution_created_correctly(
            member_id=Member.objects.get().id,
            amount_as_string="12.70",
            growing_period=self.growing_period,
        )

        mock_fire_action.assert_called_once()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_futureGrowingPeriodPicked_contractGetsCreatedWithCorrectStartDate(
        self, mock_fire_action: Mock
    ):
        post_data = self.build_valid_post_data_for_an_order_without_waiting_list()
        post_data["growing_period_id"] = self.growing_period_future.id
        TapirParameter.objects.filter(
            key=ParameterKeys.ENABLE_GROWING_PERIOD_CHOICE_DAYS_BEFORE
        ).update(value=300)

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(post_data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            "Order not confirmed because: " + (response_content["error"] or "no error"),
        )

        self.assert_order_applied_correctly(
            mock_fire_action,
            is_student=False,
            growing_period=self.growing_period_future,
        )
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assert_solidarity_contribution_created_correctly(
            member_id=Member.objects.get().id,
            amount_as_string="12.70",
            growing_period=self.growing_period_future,
        )

        mock_fire_action.assert_called_once()

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_severalPickupLocationPickedIncludingAValidOne_memberAndContractAndWaitingListEntryCreated(
        self, mock_fire_action: Mock
    ):
        post_data = self.build_valid_post_data_for_an_order_without_waiting_list()
        post_data["pickup_location_ids"] = [
            self.pickup_location_3.id,
            self.pickup_location_1.id,
            self.pickup_location_2.id,
        ]

        PickupLocationCapabilityFactory.create(
            pickup_location=self.pickup_location_3,
            max_capacity=0,
            product_type=self.product_1.type,
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=self.pickup_location_2,
            max_capacity=0,
            product_type=self.product_1.type,
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=self.pickup_location_1,
            max_capacity=100,
            product_type=self.product_1.type,
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(post_data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            "Order not confirmed because: " + (response_content["error"] or "no error"),
        )

        self.assert_order_applied_correctly(
            mock_fire_action, is_student=False, growing_period=self.growing_period
        )
        self.assertEqual(1, WaitingListEntry.objects.count())

        self.assert_waiting_list_entry_is_correct(
            shopping_cart_waiting_list={},
            pickup_location_wishes=[self.pickup_location_3, self.pickup_location_2],
            mock_fire_action=mock_fire_action,
        )
        self.assert_solidarity_contribution_created_correctly(
            member_id=Member.objects.get().id,
            amount_as_string="12.70",
            growing_period=self.growing_period,
        )

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_severalPickupLocationPickedWithNoneValid_nothingCreated(
        self, mock_fire_action: Mock
    ):
        post_data = self.build_valid_post_data_for_an_order_without_waiting_list()
        post_data["pickup_location_ids"] = [
            self.pickup_location_3.id,
            self.pickup_location_1.id,
            self.pickup_location_2.id,
        ]

        PickupLocationCapabilityFactory.create(
            pickup_location=self.pickup_location_3,
            max_capacity=0.5,
            product_type=self.product_1.type,
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=self.pickup_location_2,
            max_capacity=0.5,
            product_type=self.product_1.type,
        )
        PickupLocationCapabilityFactory.create(
            pickup_location=self.pickup_location_1,
            max_capacity=0.5,
            product_type=self.product_1.type,
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(post_data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(
            response_content["order_confirmed"],
        )
        self.assertEqual(
            "Keine der ausgewählte Verteilstationen hat genug Kapazität",
            response_content["error"],
        )
        self.assertFalse(Member.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assertFalse(SolidarityContribution.objects.exists())
        mock_fire_action.assert_not_called()

    def test_post_solidarityContributionIsTooLow_returnOrderNotConfirmedAndDontCreateMember(
        self,
    ):
        post_data = self.build_valid_post_data_for_an_order_without_waiting_list()
        post_data["solidarity_contribution"] = -1
        TapirParameter.objects.filter(
            key=ParameterKeys.HARVEST_NEGATIVE_SOLIPRICE_ENABLED
        ).update(value=SOLIDARITY_MODE_NEGATIVE_ALLOWED_IF_ENOUGH_POSITIVE)

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(post_data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertIn(
            "Solidarbeitrag zu niedrig",
            response_content["error"],
        )
        self.assertFalse(Member.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assertFalse(SolidarityContribution.objects.exists())

    def test_post_pickupLocationIsDonationLocation_returnOrderNotConfirmedAndDontCreateMember(
        self,
    ):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        TapirParameter.objects.filter(
            key=ParameterKeys.DELIVERY_DONATION_FORWARD_TO_PICKUP_LOCATION
        ).update(value=data["pickup_location_ids"][0])
        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertIn(
            "Dieser Abholort kann nicht ausgewählt werden (das ist der Sonder-Abholort für Spenden).",
            response_content["error"],
        )
        self.assertFalse(Member.objects.exists())
        self.assertFalse(WaitingListEntry.objects.exists())
        self.assertFalse(SolidarityContribution.objects.exists())

    def post_with_empty_phone_number(self, data: dict):
        data["personal_data"]["phone_number"] = ""
        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )
        self.assertStatusCode(response, 200)
        return response.json()

    def test_post_orderWithoutPhoneNumberAndPhoneNumberRequired_returnOrderNotConfirmedAndDontCreateMember(
        self,
    ):
        self._set_parameter(ParameterKeys.MEMBER_PHONE_NUMBER_REQUIRED, True)

        response_content = self.post_with_empty_phone_number(
            self.build_valid_post_data_for_an_order_without_waiting_list()
        )

        self.assertFalse(response_content["order_confirmed"])
        self.assertEqual("Bitte gib eine Telefonnummer an.", response_content["error"])
        self.assertFalse(Member.objects.exists())

    def test_post_orderWithoutPhoneNumberAndPhoneNumberNotRequired_memberCreatedWithoutPhoneNumber(
        self,
    ):
        self._set_parameter(ParameterKeys.MEMBER_PHONE_NUMBER_REQUIRED, False)

        response_content = self.post_with_empty_phone_number(
            self.build_valid_post_data_for_an_order_without_waiting_list()
        )

        self.assert_order_confirmed(response_content)
        self.assertFalse(Member.objects.get().phone_number)

    def test_post_waitingListEntryWithoutPhoneNumberAndPhoneNumberRequired_returnOrderNotConfirmedAndDontCreateEntry(
        self,
    ):
        self._set_parameter(ParameterKeys.MEMBER_PHONE_NUMBER_REQUIRED, True)

        response_content = self.post_with_empty_phone_number(
            self.build_valid_post_data_for_a_waiting_list_entry()
        )

        self.assertFalse(response_content["order_confirmed"])
        self.assertEqual("Bitte gib eine Telefonnummer an.", response_content["error"])
        self.assertFalse(WaitingListEntry.objects.exists())

    def test_post_waitingListEntryWithoutPhoneNumberAndPhoneNumberNotRequired_createsEntryWithoutPhoneNumber(
        self,
    ):
        self._set_parameter(ParameterKeys.MEMBER_PHONE_NUMBER_REQUIRED, False)

        response_content = self.post_with_empty_phone_number(
            self.build_valid_post_data_for_a_waiting_list_entry()
        )

        self.assert_order_confirmed(response_content)
        self.assertFalse(WaitingListEntry.objects.get().phone_number)

    def post_with_pseudonym(self, data: dict):
        data["personal_data"]["pseudonym"] = "Brotfan"
        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )
        self.assertStatusCode(response, 200)
        return response.json()

    def test_post_orderWithPseudonym_memberCreatedWithPseudonym(self):
        response_content = self.post_with_pseudonym(
            self.build_valid_post_data_for_an_order_without_waiting_list()
        )

        self.assert_order_confirmed(response_content)
        self.assertEqual("Brotfan", Member.objects.get().pseudonym)

    def test_post_waitingListEntryWithPseudonym_entryCreatedWithPseudonym(self):
        response_content = self.post_with_pseudonym(
            self.build_valid_post_data_for_a_waiting_list_entry()
        )

        self.assert_order_confirmed(response_content)
        self.assertEqual("Brotfan", WaitingListEntry.objects.get().pseudonym)

    def test_post_orderWithoutPseudonym_memberCreatedWithoutPseudonym(self):
        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(
                self.build_valid_post_data_for_an_order_without_waiting_list()
            ),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assert_order_confirmed(response.json())
        self.assertEqual("", Member.objects.get().pseudonym)

    def test_post_pseudonymTooLong_returnsErrorAndDontCreateMember(self):
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["personal_data"]["pseudonym"] = "x" * 151

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 400)
        self.assertFalse(Member.objects.exists())

    @patch.object(EmailVerificationService, "send_verification_email", autospec=True)
    @patch.object(OnboardingTrigger, "on_subscription_updated", autospec=True)
    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_orderWithHomeDeliveryAndSeparateAddress_memberCreatedWithDeliveryAddress(
        self, *_
    ):
        PickupLocation.objects.filter(id=self.pickup_location_1.id).update(
            is_home_delivery=True
        )
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["delivery_address"] = self._build_separate_delivery_address()

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assert_order_confirmed(response.json())
        member = Member.objects.get()
        self.assertFalse(member.delivery_same_as_billing_address)
        self.assertEqual("Lieferweg 2", member.delivery_street)
        self.assertEqual("22222", member.delivery_postcode)
        self.assertEqual("Lieferdorf", member.delivery_city)
        self.assertEqual(
            self.pickup_location_1.id,
            MemberPickupLocation.objects.get(member=member).pickup_location_id,
        )

    def test_post_orderWithHomeDeliveryAndIncompleteAddress_returnOrderNotConfirmedAndDontCreateMember(
        self,
    ):
        PickupLocation.objects.filter(id=self.pickup_location_1.id).update(
            is_home_delivery=True
        )
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["delivery_address"] = self._build_separate_delivery_address(street="")

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertEqual(
            "Für die Hauslieferung wird eine vollständige Lieferadresse (Straße, PLZ und Ort) benötigt.",
            response_content["error"],
        )
        self.assertFalse(Member.objects.exists())

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_waitingListEntryWithHomeDeliveryAndSeparateAddress_entryCreatedWithDeliveryAddress(
        self, _
    ):
        PickupLocation.objects.filter(id=self.pickup_location_2.id).update(
            is_home_delivery=True
        )
        data = self.build_valid_post_data_for_a_waiting_list_entry()
        data["delivery_address"] = self._build_separate_delivery_address()

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assert_order_confirmed(response.json())
        waiting_list_entry = WaitingListEntry.objects.get()
        self.assertFalse(waiting_list_entry.delivery_same_as_billing_address)
        self.assertEqual("Lieferweg 2", waiting_list_entry.delivery_street)
        self.assertEqual("22222", waiting_list_entry.delivery_postcode)
        self.assertEqual("Lieferdorf", waiting_list_entry.delivery_city)

    def test_post_waitingListEntryWithHomeDeliveryAndIncompleteAddress_returnsOrderNotConfirmedAndDontCreateEntry(
        self,
    ):
        PickupLocation.objects.filter(id=self.pickup_location_2.id).update(
            is_home_delivery=True
        )
        data = self.build_valid_post_data_for_a_waiting_list_entry()
        data["delivery_address"] = self._build_separate_delivery_address(city="")

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertEqual(
            "Für die Hauslieferung wird eine vollständige Lieferadresse (Straße, PLZ und Ort) benötigt.",
            response_content["error"],
        )
        self.assertFalse(WaitingListEntry.objects.exists())

    @staticmethod
    def _build_separate_delivery_address(**overrides: str) -> dict[str, Any]:
        delivery_address = {
            "same_as_billing_address": False,
            "street": "Lieferweg 2",
            "street_2": "",
            "postcode": "22222",
            "city": "Lieferdorf",
            "country": "DE",
        }
        delivery_address.update(overrides)
        return delivery_address

    @classmethod
    def build_valid_post_data_for_a_waiting_list_entry(cls) -> dict[str, Any]:
        return {
            "shopping_cart_order": {},
            "shopping_cart_waiting_list": {cls.product_1.id: 1, cls.product_2.id: 2},
            "personal_data": cls.build_valid_personal_data_waiting_list(),
            "sepa_allowed": False,
            "contract_accepted": False,
            "statute_accepted": False,
            "number_of_coop_shares": 2,
            "pickup_location_ids": [
                cls.pickup_location_1.id,
                cls.pickup_location_2.id,
                cls.pickup_location_4.id,
            ],
            "student_status_enabled": False,
            "payment_rhythm": MemberPaymentRhythm.Rhythm.SEMIANNUALLY,
            "become_member_now": False,
            "privacy_policy_read": True,
            "cancellation_policy_read": False,
            "growing_period_id": cls.growing_period.id,
            "solidarity_contribution": 0,
            "distribution_channels": [],
        }

    @classmethod
    def build_valid_post_data_for_an_order_without_waiting_list(cls) -> dict[str, Any]:
        return {
            "shopping_cart_order": {cls.product_1.id: 1, cls.product_2.id: 2},
            "shopping_cart_waiting_list": {},
            "personal_data": cls.build_valid_personal_data_order(),
            "sepa_allowed": True,
            "contract_accepted": True,
            "statute_accepted": True,
            "number_of_coop_shares": 2,
            "pickup_location_ids": [cls.pickup_location_1.id],
            "student_status_enabled": False,
            "payment_rhythm": MemberPaymentRhythm.Rhythm.SEMIANNUALLY,
            "become_member_now": None,
            "privacy_policy_read": True,
            "cancellation_policy_read": True,
            "growing_period_id": cls.growing_period.id,
            "solidarity_contribution": 12.7,
            "distribution_channels": list(
                QuestionaireTrafficSourceOption.objects.filter(
                    name__in=["Zeitung", "Suchmaschine"]
                ).values_list("id", flat=True)
            ),
        }

    @classmethod
    def build_valid_personal_data_waiting_list(cls):
        return {
            "first_name": "John",
            "last_name": "Doe",
            "email": "john@doe.de",
            "phone_number": "017628244239",
            "street": "Baker Street 221b",
            "street_2": "2nd floor",
            "postcode": "16321",
            "city": "Berlin",
            "country": "DE",
            "account_owner": "",
            "iban": "",
        }

    @classmethod
    def build_valid_personal_data_order(cls):
        data = cls.build_valid_personal_data_waiting_list()
        data.update(
            {
                "account_owner": "John S. Doe",
                "iban": "NL37RABO2067756052",
            }
        )
        return data

    def assert_personal_data_is_valid_waiting_list(
        self, waiting_list_entry: WaitingListEntry
    ):
        for field, value in self.build_valid_personal_data_waiting_list().items():
            if field in ["account_owner", "iban"]:
                continue
            self.assertEqual(value, getattr(waiting_list_entry, field))

    def assert_personal_data_is_valid_member(self, member: Member):
        for field, value in self.build_valid_personal_data_order().items():
            self.assertEqual(value, getattr(member, field))

    def assert_order_applied_correctly(
        self, mock_fire_action: Mock, is_student: bool, growing_period: GrowingPeriod
    ):
        self.assertEqual(1, Member.objects.count())
        member = Member.objects.get()
        self.assert_personal_data_is_valid_member(member)

        self.assertEqual(2, Subscription.objects.count())

        if growing_period == self.growing_period:
            contract_start_date = self.CONTRACT_START_DATE
        else:
            contract_start_date = self.CONTRACT_START_DATE_FUTURE

        subscription_1 = Subscription.objects.get(member=member, product=self.product_1)
        self.assertEqual(1, subscription_1.quantity)
        self.assertEqual(growing_period, subscription_1.period)
        self.assertEqual(contract_start_date, subscription_1.start_date)
        self.assertEqual(growing_period.end_date, subscription_1.end_date)

        subscription_2 = Subscription.objects.get(member=member, product=self.product_2)
        self.assertEqual(2, subscription_2.quantity)
        self.assertEqual(growing_period, subscription_2.period)
        self.assertEqual(contract_start_date, subscription_2.start_date)
        self.assertEqual(growing_period.end_date, subscription_2.end_date)

        if is_student:
            self.assertFalse(CoopShareTransaction.objects.exists())
            self.assertTrue(member.is_student)
        else:
            self.assertFalse(member.is_student)
            self.assertEqual(1, CoopShareTransaction.objects.count())
            coop_share_transaction = CoopShareTransaction.objects.get()
            self.assertEqual(member, coop_share_transaction.member)
            self.assertEqual(2, coop_share_transaction.quantity)

        self.assertEqual(
            MemberPaymentRhythm.Rhythm.SEMIANNUALLY,
            MemberPaymentRhythmService.get_member_payment_rhythm(
                member=member, reference_date=subscription_1.start_date, cache={}
            ),
        )

        self.assertEqual(
            self.pickup_location_1.id,
            MemberPickupLocationGetter.get_member_pickup_location_id(
                member=member, reference_date=self.now.date()
            ),
        )

        self.assert_mail_event_has_been_triggered(
            mock_fire_action,
            key=(
                Events.REGISTER_SUBSCRIPTION_WITHOUT_COOP_SHARES
                if is_student
                else Events.REGISTER_MEMBERSHIP_AND_SUBSCRIPTION
            ),
        )

        self.assertEqual(1, QuestionaireTrafficSourceResponse.objects.count())
        response = QuestionaireTrafficSourceResponse.objects.get()
        self.assertEqual(
            {"Zeitung", "Suchmaschine"},
            set(response.sources.values_list("name", flat=True)),
        )

        return member

    def assert_waiting_list_entry_is_correct(
        self,
        shopping_cart_waiting_list: dict,
        pickup_location_wishes: list[PickupLocation],
        mock_fire_action: Mock,
    ):
        self.assertEqual(1, WaitingListEntry.objects.count())
        waiting_list_entry = WaitingListEntry.objects.get()
        self.assertEqual(self.now, waiting_list_entry.privacy_consent)

        self.assertEqual(
            len(pickup_location_wishes), WaitingListPickupLocationWish.objects.count()
        )
        for index, pickup_location in enumerate(pickup_location_wishes):
            self.assertEqual(
                1,
                WaitingListPickupLocationWish.objects.filter(
                    waiting_list_entry=waiting_list_entry,
                    pickup_location=pickup_location,
                    priority=index + 1,
                ).count(),
            )

        self.assertEqual(
            len(shopping_cart_waiting_list), WaitingListProductWish.objects.count()
        )
        for product_id, quantity in shopping_cart_waiting_list.items():
            self.assertEqual(
                1,
                WaitingListProductWish.objects.filter(
                    waiting_list_entry=waiting_list_entry,
                    product_id=product_id,
                    quantity=quantity,
                ).count(),
            )

        self.assert_mail_event_has_been_triggered(
            mock_fire_action, key=Events.CONFIRMATION_REGISTRATION_IN_WAITING_LIST
        )

        return waiting_list_entry

    def assert_solidarity_contribution_created_correctly(
        self, member_id: str, amount_as_string: str, growing_period: GrowingPeriod
    ):
        self.assertEqual(1, SolidarityContribution.objects.count())
        solidarity_contribution = SolidarityContribution.objects.get()
        self.assertEqual(member_id, solidarity_contribution.member_id)
        self.assertEqual(Decimal(amount_as_string), solidarity_contribution.amount)
        if growing_period == self.growing_period:
            contract_start_date = self.CONTRACT_START_DATE
        else:
            contract_start_date = self.CONTRACT_START_DATE_FUTURE
        self.assertEqual(
            contract_start_date,
            solidarity_contribution.start_date,
        )
        self.assertEqual(growing_period.end_date, solidarity_contribution.end_date)

    @patch.object(OnboardingTrigger, "on_subscription_updated", autospec=True)
    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_withFeedback_feedbackGetsSaved(
        self, mock_fire_action: Mock, mock_on_subscription_updated: Mock
    ):
        feedback_text = "Great service, love the organic vegetables!"
        post_data = self.build_valid_post_data_for_an_order_without_waiting_list()
        post_data["feedback"] = feedback_text

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(post_data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(response_content["order_confirmed"])

        self.assertEqual(1, OrderFeedback.objects.count())
        self.assertEqual(1, Member.objects.count())
        member = Member.objects.get()
        feedback = OrderFeedback.objects.get()
        self.assertEqual(feedback_text, feedback.feedback_text)
        self.assertEqual(member, feedback.member)
        self.assertIsNone(feedback.waiting_list_entry)

    @patch.object(OnboardingTrigger, "on_subscription_updated", autospec=True)
    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_withoutFeedback_noFeedbackCreated(
        self, mock_fire_action: Mock, mock_on_subscription_updated: Mock
    ):
        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(
                self.build_valid_post_data_for_an_order_without_waiting_list()
            ),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(response_content["order_confirmed"])

        self.assertEqual(0, OrderFeedback.objects.count())

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_waitingListEntryAndOrganizationTypeCompany_createsWaitingListEntryButNoMember(
        self, mock_fire_action: Mock
    ):
        # This is a regression test for #1101 https://github.com/FoodCoopX/wirgarten-tapir/issues/1101
        # When boing through the order wizard with all products on waiting list but becoming a member now, an error was sent from
        # tapir.wirgarten.service.member.send_product_order_confirmation
        # The problem was that the member got created: on companies there are no shares,
        # there is no reason to create the member if the entire order is on waiting list

        TapirParameter.objects.filter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS
        ).update(value=LEGAL_STATUS_COMPANY)

        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["shopping_cart_order"] = {}
        data["shopping_cart_waiting_list"] = {self.product_1.id: 2}
        data["become_member_now"] = True
        ProductCapacity.objects.update(capacity=1)

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertTrue(
            response_content["order_confirmed"],
            f"Order should have been confirmed, error: {response_content["error"]}",
        )

        self.assertFalse(Member.objects.exists())
        self.assertFalse(Subscription.objects.exists())
        self.assert_waiting_list_entry_is_correct(
            shopping_cart_waiting_list=data["shopping_cart_waiting_list"],
            pickup_location_wishes=data["pickup_location_ids"],
            mock_fire_action=mock_fire_action,
        )

    def test_post_selectedPickupLocationHasACapacityLimit_endOfTrialPeriodIsCorrect(
        self,
    ):
        # This is a regression test for infra#92 https://github.com/FoodCoopX/infra/issues/92
        # The fix is in 064b3783b41d0ada2e86e12549b9f8730b427ded and d85bd6666c20e7585f8138ee4d25dd91bb79fe60
        # During capacity checks (before member creation), the member<->pickup_location links were cached
        # so the new member was cached has having no pickup location, which meant the member was getting delivered on a monday
        # pushing the first delivery by one week.

        self._set_parameter(key=ParameterKeys.TRIAL_PERIOD_DURATION, value=4)
        self._set_parameter(key=ParameterKeys.TRIAL_PERIOD_ENABLED, value=True)

        # The selected location must have a capacity limit in order to trigger the calculations that cache MemberPickupLocation
        PickupLocationCapabilityFactory.create(
            product_type=self.product_1.type, pickup_location=self.pickup_location_1
        )
        # There must be a change in the future so that PickupLocationHighestUsageAfterDateService.get_date_of_last_possible_capacity_change gives a date in the future
        MemberPickupLocationFactory.create(
            pickup_location=self.pickup_location_1,
            valid_from=self.growing_period_future.end_date,
        )

        PickupLocationOpeningTime.objects.create(
            pickup_location=self.pickup_location_1,
            day_of_week=3,
            open_time=datetime.time(hour=10),
            close_time=datetime.time(hour=11),
        )

        post_data = self.build_valid_post_data_for_an_order_without_waiting_list()
        post_data["shopping_cart_order"] = {self.product_1.id: 1}
        post_data["pickup_location_ids"] = [self.pickup_location_1.id]
        post_data["growing_period_id"] = self.growing_period.id

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(post_data),
            content_type="application/json",
        )

        self.assertStatusCode(response, expected_status_code=200)
        self.assert_order_confirmed(response.json())

        transaction = CoopShareTransaction.objects.get()
        self.assertEqual(datetime.date(2027, 7, 25), transaction.valid_at)
        self.assertEqual(
            self.CONTRACT_START_DATE, Subscription.objects.get().start_date
        )

    @patch.object(OnboardingTrigger, "on_subscription_updated", autospec=True)
    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_legalStatusIsAssociation_membershipCreatedAndNotCoopSharesCreated(
        self, mock_fire_action: Mock, mock_on_subscription_updated: Mock
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        membership_types = AssociationMembershipTypeFactory.create_batch(size=3)
        post_data = self.build_valid_post_data_for_an_order_without_waiting_list()
        post_data["association_membership_type_id"] = membership_types[1].id

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(post_data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assert_order_confirmed(response_content)
        self.assertFalse(WaitingListEntry.objects.exists())

        self.assertFalse(CoopShareTransaction.objects.exists())
        self.assertEqual(1, AssociationMembership.objects.count())
        membership = AssociationMembership.objects.get()
        self.assertEqual(membership_types[1].id, membership.type_id)

        subscription = Subscription.objects.first()
        end_of_trial_period = TrialPeriodManager.get_last_day_of_trial_period(
            contract=subscription, cache={}
        )
        self.assertEqual(
            end_of_trial_period + datetime.timedelta(days=1), membership.start_date
        )

        mock_fire_action.assert_called_once()
        self.assert_mail_event_has_been_triggered(
            mock_fire_action=mock_fire_action,
            key=Events.REGISTER_MEMBERSHIP_AND_SUBSCRIPTION,
        )
        self.assertEqual(2, mock_on_subscription_updated.call_count)

    def test_post_associationSupportingMembershipWithRequiredProduct_createsMembershipWithoutShares(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(
            key=ParameterKeys.ASSOCIATIONS_ALLOW_SUPPORTING_MEMBERSHIP, value=True
        )
        product_type = self.product_1.type
        product_type.must_be_subscribed_to = True
        product_type.save(update_fields=["must_be_subscribed_to"])
        membership_type = AssociationMembershipTypeFactory.create()
        post_data = self.build_valid_post_data_for_an_order_without_waiting_list()
        post_data.update(
            association_membership_type_id=membership_type.id,
            shopping_cart_order={},
            pickup_location_ids=[],
            become_member_now=True,
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(post_data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        self.assert_order_confirmed(response.json())
        self.assertEqual(membership_type, AssociationMembership.objects.get().type)
        self.assertFalse(Subscription.objects.exists())
        self.assertFalse(MemberPickupLocation.objects.exists())

    @patch.object(OnboardingTrigger, "on_subscription_updated", autospec=True)
    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_legalStatusIsAssociationButNoMembershipTypeSelected_orderNotConfirmed(
        self, mock_fire_action: Mock, mock_on_subscription_updated: Mock
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        AssociationMembershipTypeFactory.create_batch(size=3)
        post_data = self.build_valid_post_data_for_an_order_without_waiting_list()

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(post_data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertEqual(
            "Keine Vereinsmitgliedschaft ausgewählt", response_content["error"]
        )
        self.assertFalse(Member.objects.exists())
        mock_fire_action.assert_not_called()
        mock_on_subscription_updated.assert_not_called()

    @patch.object(OnboardingTrigger, "on_subscription_updated", autospec=True)
    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_associationSupportingMembershipNotAllowedAndOrderIsEmpty_orderNotConfirmed(
        self, mock_fire_action: Mock, mock_on_subscription_updated: Mock
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(
            key=ParameterKeys.ASSOCIATIONS_ALLOW_SUPPORTING_MEMBERSHIP, value=False
        )
        membership_types = AssociationMembershipTypeFactory.create_batch(size=3)
        post_data = self.build_valid_post_data_for_an_order_without_waiting_list()
        post_data["association_membership_type_id"] = membership_types[1].id
        post_data["shopping_cart_order"] = {}
        post_data["become_member_now"] = True

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(post_data),
            content_type="application/json",
        )

        self.assertStatusCode(response, 200)
        response_content = response.json()
        self.assertFalse(response_content["order_confirmed"])
        self.assertEqual(
            "Fördermitgliedschaften sind nicht erlaubt, es muss mindestens 1 Product ausgewählt werden",
            response_content["error"],
        )
        self.assertFalse(Member.objects.exists())
        mock_fire_action.assert_not_called()
        mock_on_subscription_updated.assert_not_called()

    @patch.object(KeycloakUserDeleteService, "delete_user_if_exists", autospec=True)
    @patch.object(EmailVerificationService, "send_verification_email", autospec=True)
    @patch.object(OnboardingTrigger, "on_subscription_updated", autospec=True)
    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_sendingOfEmailVerificationFails_changesRolledBackAndMemberDeletedFromKeycloak(
        self,
        mock_fire_action: Mock,
        mock_on_subscription_updated: Mock,
        mock_send_verification_email: Mock,
        mock_delete_user_if_exists: Mock,
    ):
        # If sending the mail verification fails, an exception will be raised by the keycloak client.
        # This will cause the transaction to rollback, the member will not be in the Tapir DB
        # However, since the mail is sent after the user is created in Keycloak, the user would still exist in keycloak.
        # This test makes sure the user is deleted in keycloak too.

        mock_send_verification_email.side_effect = KeycloakPutError()

        with self.assertRaises(KeycloakPutError):
            self.client.post(
                reverse("bestell_wizard:bestell_wizard_confirm_order"),
                data=json.dumps(
                    self.build_valid_post_data_for_an_order_without_waiting_list()
                ),
                content_type="application/json",
            )

        self.assertFalse(Member.objects.exists())

        mock_send_verification_email.assert_called_once()
        mock_delete_user_if_exists.assert_called_once()
        self.assertEqual(
            mock_send_verification_email.call_args.kwargs["user"],
            mock_delete_user_if_exists.call_args.kwargs["user"],
        )

    @patch.object(TransactionalTrigger, "fire_action", autospec=True)
    def test_post_associationSignup_createsDepositAtMembershipStart(
        self, mock_fire_action: MagicMock
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self._set_parameter(key=ParameterKeys.TRIAL_PERIOD_ENABLED, value=True)
        self._set_parameter(key=ParameterKeys.TRIAL_PERIOD_DURATION, value=4)
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data.update(
            association_membership_type_id=AssociationMembershipTypeFactory.create().id,
            association_deposit_amount="200",
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assert_order_confirmed(response.json())
        membership = AssociationMembership.objects.get()
        deposit = AssociationDepositTransaction.objects.get(member=membership.member)
        self.assertEqual(membership.start_date, deposit.valid_at)
        self.assertEqual(Decimal("200"), deposit.payments.get().amount)
        self.assertIsNone(deposit.payments.get().transaction_id)
        confirmation = next(
            call.kwargs["trigger_data"]
            for call in mock_fire_action.call_args_list
            if call.kwargs["trigger_data"].key
            == Events.REGISTER_MEMBERSHIP_AND_SUBSCRIPTION
        )
        self.assertEqual(
            "200,00", confirmation.token_data[ASSOCIATION_DEPOSIT_AGREED_AMOUNT_TOKEN]
        )

    def test_post_missingRequiredDeposit_rejectsBeforeExternalUserCreation(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data["association_membership_type_id"] = (
            AssociationMembershipTypeFactory.create().id
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assert_order_not_confirmed(
            response.json(), "Die Mindesteinlage beträgt 200,00 €."
        )
        self.mock_keycloak_client.create_user.assert_not_called()

    def test_post_depositsDisabled_ignoresDepositSelection(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data.update(
            association_membership_type_id=AssociationMembershipTypeFactory.create().id,
            association_deposit_amount="250",
            association_deposit_payment_option="individual_agreement",
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assert_order_confirmed(response.json())
        self.assertFalse(AssociationDepositTransaction.objects.exists())
        self.assertIsNone(
            AssociationMembership.objects.get().deposit_agreement_requested_at
        )

    def test_post_individualAgreement_recordsRequestWithoutDeposit(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self._set_parameter(
            key=ParameterKeys.ASSOCIATION_DEPOSIT_ALLOW_INDIVIDUAL_AGREEMENT, value=True
        )
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data.update(
            association_membership_type_id=AssociationMembershipTypeFactory.create().id,
            association_deposit_payment_option="individual_agreement",
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assert_order_confirmed(response.json())
        self.assertFalse(AssociationDepositTransaction.objects.exists())
        self.assertIsNotNone(
            AssociationMembership.objects.get().deposit_agreement_requested_at
        )

    def test_post_voluntarySupportingDeposit_createsSinglePayment(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(
            key=ParameterKeys.ASSOCIATIONS_ALLOW_SUPPORTING_MEMBERSHIP, value=True
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self._set_parameter(
            key=ParameterKeys.ASSOCIATION_DEPOSIT_SUPPORTING_MEMBERS_MUST_DEPOSIT,
            value=False,
        )
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data.update(
            association_membership_type_id=AssociationMembershipTypeFactory.create().id,
            shopping_cart_order={},
            pickup_location_ids=[],
            become_member_now=True,
            association_deposit_amount="200",
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assert_order_confirmed(response.json())
        deposit = AssociationDepositTransaction.objects.get()
        self.assertEqual(
            AssociationMembership.objects.get().member_id, deposit.member_id
        )
        self.assertEqual(Decimal("200"), deposit.payments.get().amount)

    def test_post_exemptSupportingMembershipWithoutDeposit_createsNoDeposit(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(
            key=ParameterKeys.ASSOCIATIONS_ALLOW_SUPPORTING_MEMBERSHIP, value=True
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self._set_parameter(
            key=ParameterKeys.ASSOCIATION_DEPOSIT_SUPPORTING_MEMBERS_MUST_DEPOSIT,
            value=False,
        )
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data.update(
            association_membership_type_id=AssociationMembershipTypeFactory.create().id,
            shopping_cart_order={},
            pickup_location_ids=[],
            become_member_now=True,
            association_deposit_amount="0",
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assert_order_confirmed(response.json())
        self.assertFalse(AssociationDepositTransaction.objects.exists())

    def test_post_allProductsWaitlistedAndJoiningNow_createsDepositPayment(self):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(
            key=ParameterKeys.ASSOCIATIONS_ALLOW_SUPPORTING_MEMBERSHIP, value=True
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self._set_parameter(
            key=ParameterKeys.ASSOCIATION_DEPOSIT_SUPPORTING_MEMBERS_MUST_DEPOSIT,
            value=False,
        )
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data.update(
            shopping_cart_waiting_list=data["shopping_cart_order"],
            shopping_cart_order={},
            become_member_now=True,
            association_membership_type_id=AssociationMembershipTypeFactory.create().id,
            association_deposit_amount="200",
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assert_order_confirmed(response.json())
        entry = WaitingListEntry.objects.get()
        self.assertEqual(
            Decimal("200"),
            Payment.objects.get(
                association_deposit_transaction__member=entry.member
            ).amount,
        )

    def test_post_allProductsWaitlistedAndJoiningLater_createsNoDepositPaymentOrRequest(
        self,
    ):
        self._set_parameter(
            key=ParameterKeys.ORGANISATION_LEGAL_STATUS, value=LEGAL_STATUS_ASSOCIATION
        )
        self._set_parameter(key=ParameterKeys.ASSOCIATION_DEPOSIT_ENABLED, value=True)
        self._set_parameter(
            key=ParameterKeys.ASSOCIATIONS_ALLOW_SUPPORTING_MEMBERSHIP, value=True
        )
        data = self.build_valid_post_data_for_an_order_without_waiting_list()
        data.update(
            shopping_cart_waiting_list=data["shopping_cart_order"],
            shopping_cart_order={},
            become_member_now=False,
            association_membership_type_id=AssociationMembershipTypeFactory.create().id,
            association_deposit_amount="200",
        )

        response = self.client.post(
            reverse("bestell_wizard:bestell_wizard_confirm_order"),
            data=json.dumps(data),
            content_type="application/json",
        )

        self.assert_order_confirmed(response.json())
        self.assertFalse(AssociationDepositTransaction.objects.exists())
        self.assertFalse(
            Payment.objects.filter(type=PAYMENT_TYPE_ASSOCIATION_DEPOSIT).exists()
        )
        self.assertFalse(
            AssociationMembership.objects.filter(
                deposit_agreement_requested_at__isnull=False
            ).exists()
        )
