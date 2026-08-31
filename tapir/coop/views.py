from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Sum, F
from django.shortcuts import get_object_or_404
from django.urls import reverse
from drf_spectacular.utils import extend_schema, OpenApiParameter
from keycloak import KeycloakPutError
from localflavor.generic.validators import IBANValidator
from rest_framework import viewsets, permissions
from rest_framework.exceptions import (
    ValidationError as DrfValidationError,
    PermissionDenied,
)
from rest_framework.response import Response
from rest_framework.views import APIView
from tapir.payments.services.account_identifier_normalizer import (
    AccountIdentifierNormalizer,
)
from tapir.core.services.mailman.mailing_list_unsubscriber import (
    MailingListUnsubscriber,
)
from tapir.mail.models import EmailConfigurationDispatch, StaticSegmentRecipient
from tapir.mail.services.media_library_uploader_releaser import (
    MediaLibraryUploaderReleaser,
)
from tapir.mail.triggers.transactional_trigger import (
    TransactionalTrigger,
    TransactionalTriggerData,
)

from tapir.accounts.models import EmailChangeRequest, UpdateTapirUserLogEntry, TapirUser
from tapir.accounts.services.email_normaliser import EmailNormaliser
from tapir.accounts.services.email_verification_service import EmailVerificationService
from tapir.accounts.services.keycloak_user_delete_service import (
    KeycloakUserDeleteService,
)
from tapir.accounts.services.keycloak_user_manager import KeycloakUserManager
from tapir.accounts.services.mail_change_service import MailChangeService
from tapir.configuration.parameter import get_parameter_value
from tapir.coop.serializers import (
    AdminImportMemberRequestSerializer,
    AdminImportMemberResponseSerializer,
    GetCoopShareTransactionsResponseSerializer,
    ExistingMemberPurchasesSharesRequestSerializer,
    UpdateMemberBankDataRequestSerializer,
    MemberBankDataResponseSerializer,
    MemberProfilePersonalDataResponseSerializer,
    MemberProfilePersonalDataRequestSerializer,
    MemberEmailResponseSerializer,
    MemberEmailRequestSerializer,
)
from tapir.coop.services.admin_import_member_service import (
    AdminImportMemberService,
)
from tapir.coop.services.coop_membership_cancellation_manager import (
    CoopMembershipCancellationManager,
)
from tapir.coop.services.coop_share_purchase_handler import CoopSharePurchaseHandler
from tapir.coop.services.member_needs_banking_data_checker import (
    MemberNeedsBankingDataChecker,
)
from tapir.coop.services.member_number_service import MemberNumberService
from tapir.coop.services.minimum_number_of_shares_validator import (
    MinimumNumberOfSharesValidator,
)
from tapir.coop.services.personal_data_validator import PersonalDataValidator
from tapir.deliveries.models import Joker
from tapir.generic_exports.permissions import HasCoopManagePermission
from tapir.log.models import LogEntry
from tapir.log.util import freeze_for_log
from tapir.subscriptions.serializers import (
    MemberSerializer,
    OrderConfirmationResponseSerializer,
)
from tapir.subscriptions.services.contract_start_date_calculator import (
    ContractStartDateCalculator,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.mail_events import Events
from tapir.wirgarten.models import (
    Member,
    CoopShareTransaction,
    TransferCoopSharesLogEntry,
    Payment,
    MemberPickupLocation,
    Subscription,
    Deliveries,
    WaitingListEntry,
    QuestionaireTrafficSourceResponse,
    QuestionaireCancellationReasonResponse,
    MandateReference,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import (
    check_permission_or_self,
    get_today,
    get_now,
    legal_status_is_cooperative,
    format_currency,
    format_date,
)


class ExistingMemberPurchasesSharesApiView(APIView):
    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: OrderConfirmationResponseSerializer},
        request=ExistingMemberPurchasesSharesRequestSerializer,
    )
    def post(self, request):
        serializer = ExistingMemberPurchasesSharesRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        member_id = serializer.validated_data["member_id"]
        member = get_object_or_404(Member, id=member_id)
        check_permission_or_self(pk=member_id, request=request)

        as_admin = serializer.validated_data["as_admin"]
        if serializer.validated_data["as_admin"] and not request.user.has_perm(
            Permission.Coop.MANAGE
        ):
            raise PermissionDenied("Du hast die nötige Berechtigung nicht.")

        iban = serializer.validated_data.get("iban", None)
        account_owner = serializer.validated_data.get("account_owner", None)
        number_of_shares_to_add = serializer.validated_data["number_of_shares_to_add"]
        needs_banking_data = (
            MemberNeedsBankingDataChecker.does_member_need_banking_data(member)
        )

        try:
            self.validate_everything(
                as_admin=as_admin,
                account_owner=account_owner,
                iban=iban,
                member=member,
                needs_banking_data=needs_banking_data,
                number_of_shares_to_add=number_of_shares_to_add,
            )
        except DjangoValidationError as error:
            data = {
                "order_confirmed": False,
                "error": error.message,
            }
            return Response(OrderConfirmationResponseSerializer(data).data)

        if as_admin:
            shares_valid_at = serializer.validated_data["start_date"]
        else:
            shares_valid_at = ContractStartDateCalculator.get_next_contract_start_date(
                reference_date=get_today(cache=self.cache),
                apply_buffer_time=True,
                cache=self.cache,
            )

        with transaction.atomic():
            coop_share_transaction = CoopSharePurchaseHandler.buy_cooperative_shares(
                quantity=number_of_shares_to_add,
                member=member,
                shares_valid_at=shares_valid_at,
                cache=self.cache,
                actor=request.user,
                pay_in_instalments=False,
            )
            if needs_banking_data:
                member.iban = AccountIdentifierNormalizer.normalize(iban)
                member.account_owner = account_owner
                member.sepa_consent = get_now(cache=self.cache)
                member.save()

            price_of_a_share = coop_share_transaction.share_price
            total_number_of_shares = self.get_number_of_shares_after_purchase(member)
            TransactionalTrigger.fire_action(
                TransactionalTriggerData(
                    key=Events.EXISTING_MEMBER_BUYS_COOP_SHARES,
                    recipient_id_in_base_queryset=member.id,
                    token_data={
                        "number_of_purchased_shares": number_of_shares_to_add,
                        "price_of_a_share": format_currency(price_of_a_share),
                        "price_of_the_purchased_shares": format_currency(
                            coop_share_transaction.share_price
                            * coop_share_transaction.quantity
                        ),
                        "new_shares_valid_at": format_date(
                            coop_share_transaction.valid_at
                        ),
                        "total_number_of_shares": total_number_of_shares,
                        "total_price_of_shares": format_currency(
                            total_number_of_shares * price_of_a_share
                        ),
                    },
                ),
            )

        data = {
            "order_confirmed": True,
            "error": None,
            "redirect_url": member.get_absolute_url(),
        }
        return Response(OrderConfirmationResponseSerializer(data).data)

    @classmethod
    def get_number_of_shares_after_purchase(cls, member: Member):
        return (
            member.coopsharetransaction_set.aggregate(quantity=Sum(F("quantity")))[
                "quantity"
            ]
            or 0
        )

    def validate_everything(
        self,
        as_admin: bool,
        account_owner: str | None,
        iban: str | None,
        member: Member,
        needs_banking_data: bool,
        number_of_shares_to_add: int,
    ):

        if number_of_shares_to_add <= 0:
            raise DjangoValidationError("Number of coop shares must be positive")

        if not member.is_student and not as_admin:
            self.validate_number_of_shares(
                number_of_shares_to_add=number_of_shares_to_add,
                cache=self.cache,
                member=member,
            )

        if (
            CoopMembershipCancellationManager.is_in_coop_trial(
                member, reference_date=get_today(cache=self.cache), cache=self.cache
            )
            and not as_admin
        ):
            raise DjangoValidationError(
                "Du kannst weitere Genossenschaftsanteile erst zeichnen, wenn du formal Mitglied der Genossenschaft geworden bist."
            )

        if needs_banking_data and (not iban or not account_owner):
            raise DjangoValidationError(
                "Dieses Mitglied braucht noch Bank-Daten (IBAN usw.)"
            )

    @classmethod
    def validate_number_of_shares(
        cls, number_of_shares_to_add: int, cache: dict, member: Member
    ):
        ordered_products_id_to_quantity_map = {}
        for subscription in TapirCache.get_active_and_future_subscriptions_by_member_id(
            cache=cache, reference_date=get_today(cache=cache)
        ).get(member.id, []):
            ordered_products_id_to_quantity_map[subscription.product_id] = (
                subscription.quantity
            )

        total_min_shares = (
            MinimumNumberOfSharesValidator.get_minimum_number_of_shares_for_order(
                ordered_products_id_to_quantity_map=ordered_products_id_to_quantity_map,
                cache=cache,
            )
        )

        current_shares = sum(
            [
                share_transaction.quantity
                for share_transaction in CoopShareTransaction.objects.filter(
                    member=member
                )
            ]
        )

        if current_shares + number_of_shares_to_add < total_min_shares:
            raise DjangoValidationError(
                f"The minimum final number of shares is {total_min_shares}, "
                f"this member currently has {current_shares}, adding {number_of_shares_to_add} is not enough."
            )


class GetCoopShareTransactionsApiView(APIView):
    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: GetCoopShareTransactionsResponseSerializer()},
        parameters=[
            OpenApiParameter(name="member_id", type=str, required=True),
        ],
    )
    def get(self, request):
        member_id = request.query_params.get("member_id")
        check_permission_or_self(pk=member_id, request=request)
        member = get_object_or_404(Member, id=member_id)

        data = {
            "transactions": CoopShareTransaction.objects.filter(member=member).order_by(
                "valid_at"
            ),
            "url_of_bestell_wizard": reverse(
                "bestell_wizard:bestell_wizard_coop_shares", args=[member_id]
            ),
            "contact_email": get_parameter_value(
                ParameterKeys.SITE_EMAIL, cache=self.cache
            ),
        }

        return Response(GetCoopShareTransactionsResponseSerializer(data).data)


class MemberViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]
    queryset = Member.objects.order_by("member_no", "last_name", "first_name")
    serializer_class = MemberSerializer


class DeleteMemberApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: str},
        parameters=[OpenApiParameter(name="member_id", type=str)],
    )
    def delete(self, request):
        member_id = request.query_params.get("member_id")
        member = get_object_or_404(Member, id=member_id)

        with transaction.atomic():
            EmailChangeRequest.objects.filter(user=member).delete()
            LogEntry.objects.filter(actor=member).delete()
            LogEntry.objects.filter(user=member).delete()
            TransferCoopSharesLogEntry.objects.filter(target_member=member).delete()
            Payment.objects.filter(mandate_ref__member=member).delete()
            models = [
                Joker,
                MemberPickupLocation,
                Subscription,
                CoopShareTransaction,
                Deliveries,
                WaitingListEntry,
                QuestionaireTrafficSourceResponse,
                QuestionaireCancellationReasonResponse,
                MandateReference,
            ]
            for model in models:
                model.objects.filter(member=member).delete()
            EmailConfigurationDispatch.objects.filter(
                is_sent=False,
                override_recipients__0__recipient_id_in_base_queryset=member.id,
            ).delete()

            addresses = [member.email] + list(
                member.memberextraemail_set.filter(
                    confirmed_on__isnull=False
                ).values_list("email", flat=True)
            )
            MediaLibraryUploaderReleaser.release_uploads_of_user(user=member)
            member.delete()
            transaction.on_commit(
                lambda: self._unsubscribe_addresses(addresses=addresses),
                robust=True,
            )

            KeycloakUserDeleteService.delete_user_if_exists(user=member)

        return Response("deleted")

    @staticmethod
    def _unsubscribe_addresses(addresses: list[str]):
        cache = {}
        for address in addresses:
            MailingListUnsubscriber.unsubscribe_if_address_unused(
                email=address, cache=cache
            )


class MemberBankDataApiView(APIView):
    @extend_schema(
        parameters=[OpenApiParameter(name="member_id", type=str)],
        responses={200: MemberBankDataResponseSerializer},
    )
    def get(self, request):
        member_id = request.query_params.get("member_id")
        check_permission_or_self(pk=member_id, request=request)
        member = get_object_or_404(Member, id=member_id)

        return Response(
            MemberBankDataResponseSerializer(
                {
                    "iban": member.iban or "",
                    "account_owner": member.account_owner or "",
                    "organisation_name": get_parameter_value(
                        ParameterKeys.SITE_NAME, cache={}
                    ),
                }
            ).data
        )

    @extend_schema(
        responses={200: bool},
        request=UpdateMemberBankDataRequestSerializer,
    )
    def patch(self, request):
        serializer = UpdateMemberBankDataRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        member_id = serializer.validated_data["member_id"]
        check_permission_or_self(pk=member_id, request=request)
        member = get_object_or_404(Member, id=member_id)

        iban = serializer.validated_data["iban"]
        sepa_consent = serializer.validated_data["sepa_consent"]
        self.validate(iban=iban, sepa_consent=sepa_consent)

        member_before = freeze_for_log(member)

        member.account_owner = serializer.validated_data["account_owner"]
        member.iban = AccountIdentifierNormalizer.normalize(iban)
        member.sepa_consent = get_now(cache={})

        with transaction.atomic():
            UpdateTapirUserLogEntry().populate(
                old_frozen=member_before,
                new_model=member,
                user=member,
                actor=request.user,
            ).save()

            TransactionalTrigger.fire_action(
                trigger_data=TransactionalTriggerData(
                    key=Events.MEMBERAREA_CHANGE_DATA,
                    recipient_id_in_base_queryset=member.id,
                ),
            )

            member.save()

        return Response(True)

    @staticmethod
    def validate(iban: str, sepa_consent: bool):
        IBANValidator()(iban)

        if not sepa_consent:
            raise DrfValidationError("Zustimmung für SEPA fehlt")


class MemberPersonalDataApiView(APIView):
    ALLOWED_COUNTRIES = ["DE", "AT"]

    def __init__(self, **kwargs):
        self.cache = {}
        super().__init__(**kwargs)

    @extend_schema(
        parameters=[OpenApiParameter(name="member_id", type=str)],
        responses={200: MemberProfilePersonalDataResponseSerializer},
    )
    def get(self, request):
        member_id = request.query_params.get("member_id")
        check_permission_or_self(pk=member_id, request=request)
        member = get_object_or_404(Member, id=member_id)

        is_student = None
        if legal_status_is_cooperative(cache=self.cache) and get_parameter_value(
            key=ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES,
            cache=self.cache,
        ):
            is_student = member.is_student

        return Response(
            MemberProfilePersonalDataResponseSerializer(
                {
                    "member_id": member.id,
                    "first_name": member.first_name,
                    "last_name": member.last_name,
                    "phone_number": member.phone_number or "",
                    "phone_number_landline": member.phone_number_landline,
                    "street": member.street,
                    "street_2": member.street_2,
                    "postcode": member.postcode,
                    "city": member.city,
                    "is_student": is_student,
                    "can_edit_student": self.user_can_edit_student_status(request.user),
                    "label_student_checkbox": get_parameter_value(
                        ParameterKeys.LABEL_STUDENT_CHECKBOX, cache=self.cache
                    ),
                    "can_edit_name": self.user_can_edit_name(request.user),
                    "country": str(member.country),
                    "can_edit_country": self.user_can_edit_country(request.user),
                    "contact_email": get_parameter_value(
                        ParameterKeys.SITE_EMAIL, cache=self.cache
                    ),
                    "member_number": self.get_formatted_member_number(member),
                    "phone_number_required": get_parameter_value(
                        ParameterKeys.MEMBER_PHONE_NUMBER_REQUIRED, cache=self.cache
                    ),
                    "pseudonym": member.pseudonym,
                    "pseudonym_enabled": self.is_pseudonym_enabled(),
                }
            ).data
        )

    @classmethod
    def user_can_edit_name(cls, user):
        return user.has_perm(Permission.Coop.MANAGE)

    @classmethod
    def user_can_edit_student_status(cls, user):
        return user.has_perm(Permission.Coop.MANAGE)

    @classmethod
    def user_can_edit_country(cls, user):
        return user.has_perm(Permission.Coop.MANAGE)

    def is_pseudonym_enabled(self):
        return settings.BAKERY_ENABLED

    def get_formatted_member_number(self, member: Member) -> str:
        if not MemberNumberService.should_display_member_number(
            member=member,
            reference_date=get_today(cache=self.cache),
            cache=self.cache,
        ):
            return "-"

        return (
            MemberNumberService.format_member_number(member.member_no, cache=self.cache)
            or "-"
        )

    @extend_schema(
        responses={200: OrderConfirmationResponseSerializer},
        request=MemberProfilePersonalDataRequestSerializer,
    )
    def patch(self, request):
        serializer = MemberProfilePersonalDataRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        member_id = serializer.validated_data["member_id"]
        check_permission_or_self(pk=member_id, request=request)
        member = get_object_or_404(Member, id=member_id)

        member_before = freeze_for_log(member)
        student_status_enabled = legal_status_is_cooperative(
            cache=self.cache
        ) and get_parameter_value(
            key=ParameterKeys.ALLOW_STUDENT_TO_ORDER_WITHOUT_COOP_SHARES,
            cache=self.cache,
        )

        try:
            PersonalDataValidator.validate_phone_number_is_valid(
                phone_number=serializer.validated_data["phone_number"],
                cache=self.cache,
            )
            if serializer.validated_data.get("phone_number_landline"):
                PersonalDataValidator.validate_phone_number_is_valid(
                    phone_number=serializer.validated_data["phone_number_landline"],
                    cache=self.cache,
                )
            if (
                student_status_enabled
                and serializer.validated_data["is_student"] != member.is_student
                and not self.user_can_edit_student_status(request.user)
            ):
                raise DjangoValidationError(
                    "Nur Admins dürfen den Studenten-Status ändern."
                )
            if (
                self.user_can_edit_country(request.user)
                and serializer.validated_data.get("country")
                not in self.ALLOWED_COUNTRIES
            ):
                raise DjangoValidationError(
                    f"Das Land muss eines von {', '.join(self.ALLOWED_COUNTRIES)} sein."
                )
        except DjangoValidationError as error:
            return Response(
                OrderConfirmationResponseSerializer(
                    {"order_confirmed": False, "error": error.message}
                ).data
            )

        simple_fields = [
            "phone_number",
            "phone_number_landline",
            "street",
            "street_2",
            "postcode",
            "city",
        ]
        if self.user_can_edit_name(request.user):
            simple_fields += ["first_name", "last_name"]
        if self.user_can_edit_country(request.user):
            simple_fields.append("country")
        for field in simple_fields:
            setattr(member, field, serializer.validated_data.get(field))
        member.phone_number_landline = member.phone_number_landline or None

        if student_status_enabled:
            member.is_student = serializer.validated_data["is_student"]

        if self.is_pseudonym_enabled() and "pseudonym" in serializer.validated_data:
            member.pseudonym = serializer.validated_data["pseudonym"]

        with transaction.atomic():
            UpdateTapirUserLogEntry().populate(
                old_frozen=member_before,
                new_model=member,
                user=member,
                actor=request.user,
            ).save()

            TransactionalTrigger.fire_action(
                TransactionalTriggerData(
                    key=Events.MEMBERAREA_CHANGE_DATA,
                    recipient_id_in_base_queryset=member.id,
                ),
            )

            StaticSegmentRecipient.objects.filter(email=member.email).update(
                first_name=member.first_name, last_name=member.last_name
            )
            if member.keycloak_id:
                KeycloakUserManager.update_keycloak_user_name(user=member)

            member.save()

        return Response(
            OrderConfirmationResponseSerializer(
                {"order_confirmed": True, "error": None}
            ).data
        )


class MemberEmailApiView(APIView):
    def __init__(self, **kwargs):
        self.cache = {}
        super().__init__(**kwargs)

    @extend_schema(
        parameters=[OpenApiParameter(name="member_id", type=str)],
        responses={200: MemberEmailResponseSerializer},
    )
    def get(self, request):
        member_id = request.query_params.get("member_id")
        check_permission_or_self(pk=member_id, request=request)
        member = get_object_or_404(Member, id=member_id)

        return Response(
            MemberEmailResponseSerializer(
                {
                    "email": member.email,
                    "verified": EmailVerificationService.is_user_email_verified(
                        user=member
                    ),
                    "contact_email": get_parameter_value(
                        ParameterKeys.SITE_EMAIL, cache=self.cache
                    ),
                    "is_admin": request.user.has_perm(Permission.Coop.MANAGE),
                }
            ).data
        )

    @extend_schema(
        responses={200: OrderConfirmationResponseSerializer},
        request=MemberEmailRequestSerializer,
    )
    def post(self, request):
        serializer = MemberEmailRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        member_id = serializer.validated_data["member_id"]
        check_permission_or_self(pk=member_id, request=request)
        member = get_object_or_404(Member, id=member_id)

        new_email = EmailNormaliser.normalise(serializer.validated_data["email"])

        try:
            if new_email == member.email:
                raise DjangoValidationError(
                    "Das ist schon die bestehende E-Mail-Adresse"
                )

            PersonalDataValidator.validate_email_address_not_in_use(
                email=new_email,
                check_waiting_list=True,
            )
        except DjangoValidationError as error:
            return Response(
                OrderConfirmationResponseSerializer(
                    {"order_confirmed": False, "error": error.message}
                ).data
            )

        with transaction.atomic():
            KeycloakUserManager.create_keycloak_user_if_necessary(
                user=member, initial_password=None
            )

            if EmailVerificationService.is_user_email_verified(user=member):
                MailChangeService.start_email_change_process(
                    user=member, new_email=new_email, orig_email=member.email
                )
            else:
                self.update_mail_and_send_verification_mail(
                    member=member, new_email=new_email, actor=request.user
                )

        return Response(
            OrderConfirmationResponseSerializer(
                {"order_confirmed": True, "error": None}
            ).data
        )

    def update_mail_and_send_verification_mail(
        self, member: Member, new_email: str, actor: TapirUser
    ):
        email_before = member.email
        member_before = freeze_for_log(member)
        MailChangeService.apply_mail_change(
            user=member, new_email=new_email, actor=actor, cache=self.cache
        )
        UpdateTapirUserLogEntry().populate(
            old_frozen=member_before,
            new_model=member,
            user=member,
            actor=actor,
        ).save()

        try:
            EmailVerificationService.send_verification_email(user=member, actor=actor)
        except KeycloakPutError:
            kc = KeycloakUserManager.get_keycloak_client()
            kc.update_user(
                user_id=member.keycloak_id,
                payload={
                    "email": email_before,
                },
            )
            raise


class AdminImportMemberApiView(APIView):
    """Admin-only direct DB import endpoint.

    Bypasses the BestellWizard validator pipeline (``validate_phone_number_is_valid``
    / ``validate_email_address_not_in_use``) and Keycloak sync, so admins can
    import legacy data that would otherwise be rejected. No welcome / SEPA /
    onboarding emails are sent — those have to be triggered out-of-band.
    """

    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        request=AdminImportMemberRequestSerializer,
        responses={200: AdminImportMemberResponseSerializer},
    )
    def post(self, request):
        serializer = AdminImportMemberRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        member, was_existing = AdminImportMemberService.import_member(
            validated_data=serializer.validated_data,
            actor=request.user,
        )

        return Response(
            AdminImportMemberResponseSerializer(
                {
                    "member_id": str(member.id),
                    "was_existing": was_existing,
                    "order_imported": True,
                }
            ).data
        )
