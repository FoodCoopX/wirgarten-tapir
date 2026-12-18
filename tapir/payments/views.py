import datetime
import random
from decimal import Decimal
from urllib.parse import parse_qs, urlencode

from django.conf import settings
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Min, Q, Sum
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView
from django_filters.views import FilterView
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, permissions
from rest_framework.exceptions import PermissionDenied
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import ListField
from rest_framework.views import APIView
from rest_framework.viewsets import ReadOnlyModelViewSet

from tapir.associations.models import AssociationMembership
from tapir.configuration.parameter import get_parameter_value
from tapir.deliveries.models import Joker
from tapir.generic_exports.permissions import HasCoopManagePermission
from tapir.invoice.config import (
    INVOICE_DOCUMENT_TYPE_CREDIT_NOTE,
    INVOICE_DOCUMENT_TYPE_INVOICE,
)
from tapir.log.util import freeze_for_log
from tapir.payments import config as payments_config
from tapir.payments.config import (
    CREDIT_SOURCE_ADMIN,
    IntendedUseTokens,
    PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT,
    PAYMENT_TYPE_CREDIT_PAYOUT,
)
from tapir.payments.filters import (
    PAYMENT_COMPUTED_ORDERINGS,
    MemberPaymentFilter,
    get_payment_type_label,
)
from tapir.payments.permissions import IsPaymentExportExclusionEnabled
from tapir.payments.models import (
    MemberPaymentRhythm,
    MemberCredit,
    MemberCreditCreatedLogEntry,
    MemberCreditSettledLogEntry,
    PaymentExportExclusionPeriod,
    PaymentExportExclusionPeriodCreatedLogEntry,
    PaymentExportExclusionPeriodUpdatedLogEntry,
    PaymentExportExclusionPeriodDeletedLogEntry,
)
from tapir.payments.serializers import (
    MemberPaymentRhythmDataSerializer,
    FuturePaymentsResponseSerializer,
    PastPaymentsResponseSerializer,
    ExtendedMemberCreditSerializer,
    MemberCreditCreateSerializer,
    MemberCreditUpdateSerializer,
    CabLoggedInUserChangeTargetsPaymentRhythmResponseSerializer,
    MandateReferencePreviewResponseSerializer,
    PaymentIntendedUsePreviewResponseSerializer,
    PaymentTransactionSerializer,
    PaymentTransactionDetailsSerializer,
    JokerCreditIntendedUsePreviewResponseSerializer,
    MemberNeedingBankingDataSerializer,
    PaymentExportExclusionPeriodSerializer,
    PaymentExportExclusionPeriodOverviewSerializer,
    PaymentExportExclusionPeriodCreateRequestSerializer,
    PaymentExportExclusionPeriodUpdateRequestSerializer,
)
from tapir.payments.services.payment_export_exclusion_period_service import (
    PaymentExportExclusionPeriodService,
)
from tapir.payments.services.payments_help_text_settings_builder import (
    PaymentsHelpTextSettingsBuilder,
)
from tapir.payments.services.payment_export_exclusion_period_validator import (
    PaymentExportExclusionPeriodValidator,
)
from tapir.payments.services.credit_payout_service import CreditPayoutService
from tapir.payments.services.intended_use_pattern_expander import (
    IntendedUsePatternExpander,
)
from tapir.payments.services.mandate_reference_provider import MandateReferenceProvider
from tapir.payments.services.member_credit_service import MemberCreditService
from tapir.payments.services.member_payment_rhythm_service import (
    MemberPaymentRhythmService,
)
from tapir.payments.services.month_payment_builder import MonthPaymentBuilder
from tapir.payments.services.month_payment_builder_association_membership import (
    MonthPaymentBuilderAssociationMembership,
)
from tapir.payments.services.month_payment_builder_delivery_charges import (
    MonthPaymentBuilderDeliveryCharges,
)
from tapir.payments.services.month_payment_builder_solidarity_contributions import (
    MonthPaymentBuilderSolidarityContributions,
)
from tapir.payments.services.pain_008_xml_string_generator import (
    Pain008XmlGenericException,
)
from tapir.payments.services.payment_export_builder import PaymentExportBuilder
from tapir.payments.services.payment_export_intended_use_builder import (
    PaymentExportIntendedUseBuilder,
)
from tapir.payments.types import ExpandedIntendedUse
from tapir.payments.services.subscription_payments_rebuilder import (
    SubscriptionPaymentsRebuilder,
)
from tapir.solidarity_contribution.models import SolidarityContribution
from tapir.subscriptions.serializers import OrderConfirmationResponseSerializer
from tapir.subscriptions.services.automatic_solidarity_contribution_renewal_service import (
    AutomaticSolidarityContributionRenewalService,
)
from tapir.subscriptions.services.automatic_subscription_renewal_service import (
    AutomaticSubscriptionRenewalService,
)
from tapir.utils.services.date_range_overlap_checker import DateRangeOverlapChecker
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import (
    get_first_of_next_month,
    get_last_day_of_month,
    get_monday,
    get_next_sunday,
)
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import (
    Payment,
    MandateReference,
    Member,
    PickupLocation,
    Subscription,
    ProductType,
    PaymentTransaction,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.utils import (
    check_permission_or_self,
    get_today,
    format_date,
    format_currency,
)


class GetFutureMemberPaymentsApiView(APIView):
    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: FuturePaymentsResponseSerializer},
        parameters=[OpenApiParameter(name="member_id", type=str)],
    )
    def get(self, request):
        member_id = request.query_params.get("member_id")
        check_permission_or_self(pk=member_id, request=request)
        if not request.user.has_perm(
            Permission.Coop.MANAGE
        ) and not get_parameter_value(
            ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, cache=self.cache
        ):
            raise PermissionDenied()

        member_payments = self.get_due_and_future_payments(member_id)
        extended_payments = self.build_extended_payments(
            member_id=member_id, member_payments=member_payments, cache=self.cache
        )

        member_credits = MemberCredit.objects.filter(
            member_id=member_id,
            due_date__gte=get_today(cache=self.cache),
            settled_on__isnull=True,
        ).order_by("due_date")

        return Response(
            FuturePaymentsResponseSerializer(
                {
                    "payments": sorted(
                        extended_payments,
                        key=lambda extended_payment: extended_payment[
                            "payment"
                        ].due_date,
                    ),
                    "credits": member_credits,
                    "trial_period_enabled": get_parameter_value(
                        key=ParameterKeys.TRIAL_PERIOD_ENABLED, cache=self.cache
                    ),
                    "help_text_settings": PaymentsHelpTextSettingsBuilder.build_settings(
                        member=get_object_or_404(Member, id=member_id),
                        cache=self.cache,
                    ),
                },
                context={"cache": self.cache},
            ).data
        )

    def get_due_and_future_payments(self, member_id):
        mandate_ref_ids = MandateReference.objects.filter(
            member_id=member_id
        ).values_list("ref", flat=True)
        member_payments = set(
            Payment.objects.filter(mandate_ref__ref__in=mandate_ref_ids)
            .filter(
                Q(
                    due_date__gte=get_today(cache=self.cache),
                )
                | Q(status=Payment.PaymentStatus.OPEN)
            )
            .select_related("mandate_ref", "coop_share_transaction")
            .prefetch_related("coop_share_transaction__payments")
        )
        current_month = get_today(cache=self.cache)
        current_month = current_month.replace(day=1)
        generated_payments = set()
        for _ in range(12):
            payments = MonthPaymentBuilder.build_payments_for_month(
                reference_date=current_month,
                cache=self.cache,
                generated_payments=generated_payments,
                member_id=member_id,
            )
            member_payments.update(
                [
                    payment
                    for payment in payments
                    if payment.mandate_ref_id in mandate_ref_ids
                ]
            )
            generated_payments.update(member_payments)
            current_month = get_first_of_next_month(current_month)
        return member_payments

    @classmethod
    def build_extended_payments(
        cls, member_id: str, member_payments: set[Payment], cache: dict
    ):
        extended_payments = []
        existing_subscriptions = TapirCache.get_all_subscriptions_for_member(
            member_id=member_id, cache=cache
        )
        existing_contributions = TapirCache.get_all_solidarity_contributions_for_member(
            member_id=member_id, cache=cache
        )
        existing_memberships = [
            membership
            for membership in TapirCache.get_all_association_memberships(cache=cache)
            if membership.member_id == member_id
        ]
        for payment in member_payments:
            subscriptions = []
            coop_share_transactions = []
            solidarity_contributions = []
            delivery_charge_pickup_location = None
            association_memberships = []
            delivery_dates = []
            number_of_instalments = None

            match payment.type:
                case payments_config.PAYMENT_TYPE_COOP_SHARES:
                    if payment.coop_share_transaction is not None:
                        coop_share_transactions = [payment.coop_share_transaction]
                        if payment.instalment_number is not None:
                            # all() instead of count() to use the prefetched payments
                            number_of_instalments = len(
                                payment.coop_share_transaction.payments.all()
                            )
                case (
                    MonthPaymentBuilderSolidarityContributions.PAYMENT_TYPE_SOLIDARITY_CONTRIBUTION
                ):
                    solidarity_contributions = (
                        cls.get_relevant_solidarity_contributions(
                            existing_contributions=existing_contributions,
                            member_id=member_id,
                            payment=payment,
                            cache=cache,
                        )
                    )
                case MonthPaymentBuilderDeliveryCharges.PAYMENT_TYPE_DELIVERY_CHARGE:
                    delivery_charge_pickup_location = (
                        cls.get_delivery_charge_pickup_location(
                            payment=payment, cache=cache
                        )
                    )
                    delivery_dates = MonthPaymentBuilderDeliveryCharges.get_billable_delivery_dates_in_range(
                        subscriptions=cls.get_relevant_subscriptions(
                            existing_subscriptions=existing_subscriptions,
                            member_id=member_id,
                            payment=payment,
                            cache=cache,
                            filter_by_payment_type=False,
                        ),
                        range_start=get_monday(
                            payment.subscription_payment_range_start
                        ),
                        range_end=get_next_sunday(
                            payment.subscription_payment_range_end
                        ),
                        cache=cache,
                    )
                case (
                    MonthPaymentBuilderAssociationMembership.PAYMENT_TYPE_ASSOCIATION_MEMBERSHIP
                ):
                    association_memberships = cls.get_relevant_association_memberships(
                        existing_memberships=existing_memberships,
                        payment=payment,
                    )
                case _:
                    subscriptions = cls.get_relevant_subscriptions(
                        existing_subscriptions=existing_subscriptions,
                        member_id=member_id,
                        payment=payment,
                        cache=cache,
                        filter_by_payment_type=True,
                    )

            extended_payments.append(
                {
                    "payment": payment,
                    "subscriptions": subscriptions,
                    "coop_share_transactions": coop_share_transactions,
                    "solidarity_contributions": solidarity_contributions,
                    "delivery_charge_pickup_location": delivery_charge_pickup_location,
                    "association_memberships": sorted(
                        association_memberships,
                        key=lambda membership: membership.start_date,
                    ),
                    "delivery_dates": delivery_dates,
                    "number_of_instalments": number_of_instalments,
                    "excluded_from_export": PaymentExportExclusionPeriodService.is_payment_excluded(
                        payment=payment, cache=cache
                    ),
                }
            )
        return extended_payments

    @classmethod
    def get_delivery_charge_pickup_location(
        cls, payment: Payment, cache: dict
    ) -> PickupLocation | None:
        if payment.pickup_location_id is None:
            return None
        return TapirCache.get_pickup_location_by_id(
            cache=cache, pickup_location_id=payment.pickup_location_id
        )

    @classmethod
    def get_relevant_subscriptions(
        cls,
        existing_subscriptions: list[Subscription],
        member_id: str,
        payment: Payment,
        cache: dict,
        filter_by_payment_type: bool,
    ):
        planned_renewed_subscriptions = [
            AutomaticSubscriptionRenewalService.build_renewed_subscription(
                subscription=subscription, cache=cache
            )
            for subscription in AutomaticSubscriptionRenewalService.get_subscriptions_that_will_be_renewed(
                reference_date=payment.due_date, cache=cache
            )
            if subscription.member_id == member_id
        ]
        subscriptions = [
            subscription
            for subscription in existing_subscriptions + planned_renewed_subscriptions
            if (
                subscription.product.type.name == payment.type
                or not filter_by_payment_type
            )
            and DateRangeOverlapChecker.do_ranges_overlap(
                range_1_start=subscription.start_date,
                range_1_end=subscription.end_date,
                range_2_start=payment.subscription_payment_range_start,
                range_2_end=payment.subscription_payment_range_end,
            )
        ]
        return subscriptions

    @classmethod
    def get_relevant_solidarity_contributions(
        cls,
        existing_contributions: list[SolidarityContribution],
        member_id: str,
        payment: Payment,
        cache: dict,
    ):
        planned_renewed_contributions = [
            AutomaticSolidarityContributionRenewalService.build_renewed_contribution(
                contribution=contribution, cache=cache
            )
            for contribution in AutomaticSolidarityContributionRenewalService.get_contributions_that_will_be_renewed(
                reference_date=payment.due_date, cache=cache
            )
            if contribution.member_id == member_id
        ]
        contributions = [
            contribution
            for contribution in existing_contributions + planned_renewed_contributions
            if DateRangeOverlapChecker.do_ranges_overlap(
                range_1_start=contribution.start_date,
                range_1_end=contribution.end_date,
                range_2_start=payment.subscription_payment_range_start,
                range_2_end=payment.subscription_payment_range_end,
            )
        ]
        return contributions

    @classmethod
    def get_relevant_association_memberships(
        cls,
        existing_memberships: list[AssociationMembership],
        payment: Payment,
    ):
        return [
            membership
            for membership in existing_memberships
            if DateRangeOverlapChecker.do_ranges_overlap(
                range_1_start=membership.start_date,
                range_1_end=membership.end_date,
                range_2_start=payment.subscription_payment_range_start,
                range_2_end=payment.subscription_payment_range_end,
            )
        ]


class GetPastMemberPaymentsApiView(APIView):
    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: PastPaymentsResponseSerializer},
        parameters=[OpenApiParameter(name="member_id", type=str)],
    )
    def get(self, request):
        member_id = request.query_params.get("member_id")
        check_permission_or_self(pk=member_id, request=request)
        if not request.user.has_perm(
            Permission.Coop.MANAGE
        ) and not get_parameter_value(
            ParameterKeys.MEMBERS_CAN_SEE_OWN_PAYMENTS, cache=self.cache
        ):
            raise PermissionDenied()

        member_payments = self.get_past_payments(member_id)
        extended_payments = GetFutureMemberPaymentsApiView.build_extended_payments(
            member_id=member_id, member_payments=member_payments, cache=self.cache
        )

        is_due_in_the_past = Q(due_date__lte=get_today(cache=self.cache))
        is_already_settled = Q(settled_on__isnull=False)
        member_credits = MemberCredit.objects.filter(
            is_due_in_the_past | is_already_settled, member_id=member_id
        ).order_by("-due_date")

        return Response(
            PastPaymentsResponseSerializer(
                {
                    "payments": sorted(
                        extended_payments,
                        key=lambda extended_payment: extended_payment[
                            "payment"
                        ].due_date,
                        reverse=True,
                    ),
                    "credits": member_credits,
                    "trial_period_enabled": get_parameter_value(
                        key=ParameterKeys.TRIAL_PERIOD_ENABLED, cache=self.cache
                    ),
                },
                context={"cache": self.cache},
            ).data
        )

    def get_past_payments(self, member_id):
        mandate_ref_ids = MandateReference.objects.filter(
            member_id=member_id
        ).values_list("ref", flat=True)

        member_payments = set(
            Payment.objects.filter(mandate_ref__ref__in=mandate_ref_ids)
            .filter(due_date__lte=get_today(cache=self.cache))
            .select_related("coop_share_transaction")
            .prefetch_related("coop_share_transaction__payments")
        )

        return member_payments


class GetMemberPaymentRhythmDataApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: MemberPaymentRhythmDataSerializer},
        parameters=[OpenApiParameter(name="member_id", type=str)],
    )
    def get(self, request):
        member = get_object_or_404(Member, id=request.query_params.get("member_id"))
        date = MemberPaymentRhythmService.get_date_of_next_payment_rhythm_change(
            member=member, reference_date=get_today(cache=self.cache), cache=self.cache
        )
        current_rhythm = MemberPaymentRhythmService.get_member_payment_rhythm(
            member=member,
            reference_date=get_today(cache=self.cache),
            cache=self.cache,
        )
        allowed_rhythms = {
            rhythm: MemberPaymentRhythmService.get_rhythm_display_name(rhythm=rhythm)
            for rhythm in MemberPaymentRhythmService.get_allowed_rhythms(
                cache=self.cache
            )
        }

        return Response(
            MemberPaymentRhythmDataSerializer(
                {
                    "date_of_next_rhythm_change": date,
                    "current_rhythm": current_rhythm,
                    "allowed_rhythms": allowed_rhythms,
                    "rhythm_history": MemberPaymentRhythm.objects.filter(
                        member=member
                    ).order_by("valid_from"),
                }
            ).data
        )


class SetMemberPaymentRhythmApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: str},
        request=inline_serializer(
            name="payment_rhythm_serializer",
            fields={
                "rhythm": serializers.CharField(),
                "member_id": serializers.CharField(),
            },
        ),
    )
    def post(self, request):
        member = get_object_or_404(Member, id=request.data["member_id"])

        rhythm = request.data.get("rhythm")
        if not MemberPaymentRhythmService.is_payment_rhythm_allowed(
            rhythm, cache=self.cache
        ):
            raise ValidationError(
                f"Dieses Zahlungsintervall {rhythm} ist nicht erlaubt, erlaubt sind: {MemberPaymentRhythmService.get_allowed_rhythms(cache=self.cache)}"
            )

        valid_from = MemberPaymentRhythmService.get_date_of_next_payment_rhythm_change(
            member=member, reference_date=get_today(cache=self.cache), cache=self.cache
        )
        MemberPaymentRhythmService.assign_payment_rhythm_to_member(
            member=member,
            rhythm=rhythm,
            valid_from=valid_from,
            cache=self.cache,
            actor=request.user,
        )

        return Response("OK")


class MemberCreditCreateApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(responses={200: str}, request=MemberCreditCreateSerializer)
    def post(self, request):
        serializer = MemberCreditCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data["due_date"] < get_today(cache=self.cache):
            return Response(
                "Eine Gutschrift kann nicht in der Vergangenheit erstellt werden.",
                status=400,
            )

        member = get_object_or_404(Member, id=serializer.validated_data["member_id"])

        member_credit = MemberCredit.objects.create(
            due_date=serializer.validated_data["due_date"],
            member=member,
            amount=serializer.validated_data["amount"],
            purpose=serializer.validated_data["purpose"],
            comment=serializer.validated_data["comment"],
            source=CREDIT_SOURCE_ADMIN,
        )

        MemberCreditCreatedLogEntry().populate(
            model=member_credit, user=member, actor=request.user
        ).save()
        CreditPayoutService.create_payout(credit=member_credit, cache=self.cache)

        return Response("OK")


class MemberCreditUpdateApiView(APIView):
    """Change a credit while its payout is still open and no credit note documents it."""

    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(responses={200: str}, request=MemberCreditUpdateSerializer)
    def post(self, request):
        serializer = MemberCreditUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        member_credit = get_object_or_404(
            MemberCredit, id=serializer.validated_data["credit_id"]
        )
        if not MemberCreditService.can_be_changed(credit=member_credit):
            return Response(
                "Eine Gutschrift, deren Auszahlung bereits exportiert oder bezahlt ist, "
                "kann nicht mehr verändert werden.",
                status=400,
            )
        if serializer.validated_data["due_date"] < get_today(cache=self.cache):
            return Response(
                "Eine Gutschrift kann nicht in die Vergangenheit verschoben werden.",
                status=400,
            )
        MemberCreditService.update(
            credit=member_credit,
            due_date=serializer.validated_data["due_date"],
            amount=serializer.validated_data["amount"],
            purpose=serializer.validated_data["purpose"],
            comment=serializer.validated_data["comment"],
        )
        return Response("OK")


class MemberCreditDeleteApiView(APIView):
    """Delete a credit while its payout is still open and no credit note documents it."""

    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: str},
        request=inline_serializer(
            name="MemberCreditDelete",
            fields={"credit_id": serializers.CharField()},
        ),
    )
    def post(self, request):
        member_credit = get_object_or_404(
            MemberCredit, id=request.data.get("credit_id")
        )
        if not MemberCreditService.can_be_changed(credit=member_credit):
            return Response(
                "Eine Gutschrift, deren Auszahlung bereits exportiert oder bezahlt ist, "
                "kann nicht mehr gelöscht werden.",
                status=400,
            )
        MemberCreditService.delete(credit=member_credit)
        return Response("OK")


class MemberCreditMarkPaidApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: str},
        request=inline_serializer(
            name="MemberCreditMarkPaid",
            fields={
                "credit_ids": ListField(child=serializers.CharField()),
            },
        ),
    )
    def post(self, request):
        credit_ids = request.data.get("credit_ids", [])
        if not credit_ids:
            return Response(
                "Bitte wählen Sie mindestens eine Gutschrift aus.", status=400
            )
        member_credits = list(
            MemberCredit.objects.select_related("payout_payment").filter(
                id__in=credit_ids
            )
        )
        if len(member_credits) != len(set(credit_ids)):
            return Response(
                "Mindestens eine Gutschrift wurde nicht gefunden. Bitte laden Sie die Liste neu.",
                status=400,
            )
        for credit in member_credits:
            payout = credit.payout_payment
            if payout is None:
                return Response(
                    "Mindestens eine Gutschrift hat keine Auszahlung. Bitte laden Sie die Liste neu.",
                    status=400,
                )
            if payout.status == Payment.PaymentStatus.PAID:
                return Response(
                    "Mindestens eine ausgewählte Gutschrift ist bereits als bezahlt markiert. "
                    "Bitte laden Sie die Liste neu.",
                    status=400,
                )

        count = MemberCreditService.mark_paid(
            credits=member_credits, actor=request.user
        )
        return Response(f"OK ({count} als bezahlt markiert)")


class CabLoggedInUserChangeTargetsPaymentRhythm(APIView):
    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: CabLoggedInUserChangeTargetsPaymentRhythmResponseSerializer},
        parameters=[OpenApiParameter(name="member_id", type=str)],
    )
    def get(self, request):
        member_id = request.query_params.get("member_id")
        member = get_object_or_404(Member, id=member_id)
        check_permission_or_self(member_id, request)

        if request.user.has_perm(Permission.Coop.MANAGE):
            can_change = True

        else:
            can_change = (
                TapirCache.get_member_payment_rhythm_object(
                    member=member,
                    reference_date=get_today(cache=self.cache),
                    cache=self.cache,
                )
                is None
            )

        current_rhythm = MemberPaymentRhythmService.get_member_payment_rhythm(
            member=member, reference_date=get_today(cache=self.cache), cache=self.cache
        )

        data = {"can_change": can_change, "current_rhythm": current_rhythm}

        return Response(
            CabLoggedInUserChangeTargetsPaymentRhythmResponseSerializer(data).data
        )


class MandateReferencePreviewApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: MandateReferencePreviewResponseSerializer},
        parameters=[OpenApiParameter(name="pattern", type=str)],
    )
    def get(self, request):
        member_a = Member(first_name="John", last_name="Doe", member_no=17)
        member_b = Member(
            first_name="Maximilian", last_name="Mustermann", member_no=123456
        )
        pattern = request.query_params.get("pattern")
        cache = {}

        try:
            data = {
                self._build_member_preview(
                    member_a
                ): MandateReferenceProvider.build_mandate_ref(
                    member=member_a, pattern=pattern, cache=cache
                ),
                self._build_member_preview(
                    member_b
                ): MandateReferenceProvider.build_mandate_ref(
                    member=member_b, pattern=pattern, cache=cache
                ),
            }
        except Exception as error:
            return Response(
                MandateReferencePreviewResponseSerializer(
                    {"previews": {}, "error": str(error)}
                ).data
            )

        return Response(
            MandateReferencePreviewResponseSerializer(
                {"previews": data, "error": ""}
            ).data
        )

    @staticmethod
    def _build_member_preview(member: Member) -> str:
        return f"{member.first_name} {member.last_name} #{member.member_no}"


class BaseIntendedUsePreviewApiView(APIView):
    EMPTY_PREVIEW = ExpandedIntendedUse(text="", truncated=False)

    @classmethod
    def _finalize_previews(cls, response_data: dict) -> None:
        response_data["warning"] = (
            "Der Verwendungszweck ist zu lang: In mindestens einer Vorschau wurde er "
            f"auf {IntendedUsePatternExpander.MAX_LENGTH} Zeichen gekürzt."
            if any(preview.truncated for preview in response_data["previews_new"])
            else ""
        )
        for key in ["previews_old", "previews_new"]:
            response_data[key] = [preview.text for preview in response_data[key]]


class PaymentIntendedUsePreviewContractsApiView(BaseIntendedUsePreviewApiView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: PaymentIntendedUsePreviewResponseSerializer},
        parameters=[
            OpenApiParameter(name="pattern_old", type=str, required=True),
            OpenApiParameter(name="pattern_new", type=str, required=True),
        ],
    )
    def get(self, request):
        pattern_old = request.query_params.get("pattern_old", "")
        pattern_new = request.query_params.get("pattern_new", "")
        cache = {}

        payments = self._get_random_payments(cache=cache)

        response_data = {
            "previews_old": [self.EMPTY_PREVIEW for _ in payments],
            "previews_new": [self.EMPTY_PREVIEW for _ in payments],
            "error": "",
            "tokens": IntendedUseTokens.COMMON_TOKENS
            + IntendedUseTokens.CONTRACT_TOKENS,
            "payments": payments,
            "members": [payment.mandate_ref.member for payment in payments],
        }
        try:
            response_data["previews_old"] = [
                IntendedUsePatternExpander.expand_pattern_contracts(
                    pattern=pattern_old, payment=payment, cache=cache
                )
                for payment in payments
            ]
            response_data["previews_new"] = [
                IntendedUsePatternExpander.expand_pattern_contracts(
                    pattern=pattern_new, payment=payment, cache=cache
                )
                for payment in payments
            ]
            self._add_fake_data(
                response_data=response_data,
                pattern_old=pattern_old,
                pattern_new=pattern_new,
                cache=cache,
            )
        except Exception as error:
            response_data["error"] = getattr(error, "message", repr(error))

        self._finalize_previews(response_data)
        return Response(PaymentIntendedUsePreviewResponseSerializer(response_data).data)

    @classmethod
    def _get_random_payments(cls, cache: dict):
        first_subscription = Subscription.objects.order_by("start_date").first()
        if first_subscription is None:
            return []

        min_date = first_subscription.start_date
        max_date = min(
            Subscription.objects.order_by("start_date").last().start_date,
            get_today(cache=cache),
        )
        if max_date <= min_date:
            temp = max_date
            max_date = min_date
            min_date = temp
        random_date = min_date + datetime.timedelta(
            days=random.randint(0, (max_date - min_date).days)
        )
        payments = (
            Payment.objects.exclude(type__in=payments_config.ONE_OFF_TRANSACTION_TYPES)
            .filter(due_date__year=random_date.year, due_date__month=random_date.month)
            .select_related("mandate_ref")
        )

        combined_payments = list(
            PaymentExportBuilder.combine_contract_payments_by_mandate_ref(
                payments=list(payments)
            ).values()
        )
        payments = random.sample(combined_payments, k=min(len(combined_payments), 5))
        return sorted(
            payments,
            key=lambda payment: (
                payment.mandate_ref.member.member_no or 0,
                payment.mandate_ref.member.last_name,
            ),
        )

    @classmethod
    def _add_fake_data(
        cls, response_data: dict, pattern_old: str, pattern_new: str, cache: dict
    ):
        fake_members = [
            Member(first_name="John", last_name="Doe", member_no=14, id="14"),
            Member(
                first_name="Maximilian",
                last_name="Mustermann",
                member_no=123456,
                id="123456",
            ),
        ]

        today = get_today(cache=cache)

        for fake_member in fake_members:
            is_short_member = fake_member.first_name == "John"

            token_value_overrides = {
                IntendedUseTokens.MONTHLY_PRICE_CONTRACTS_WITHOUT_SOLI: format_currency(
                    10 if is_short_member else 100
                ),
                IntendedUseTokens.MONTHLY_PRICE_CONTRACTS_WITH_SOLI: format_currency(
                    5 if is_short_member else 150
                ),
                IntendedUseTokens.MONTHLY_PRICE_JUST_SOLI: format_currency(
                    -5 if is_short_member else 50
                ),
                IntendedUseTokens.TOTAL_PRICE_CONTRACTS_WITHOUT_SOLI: format_currency(
                    10 if is_short_member else 1200
                ),
                IntendedUseTokens.TOTAL_PRICE_CONTRACTS_WITH_SOLI: format_currency(
                    5 if is_short_member else 900
                ),
                IntendedUseTokens.TOTAL_PRICE_JUST_SOLI: format_currency(
                    -5 if is_short_member else 300
                ),
                IntendedUseTokens.PAYMENT_RHYTHM: (
                    MemberPaymentRhythm.Rhythm.MONTHLY.label
                    if is_short_member
                    else MemberPaymentRhythm.Rhythm.QUARTERLY.label
                ),
            }

            contract_names = cls._build_fake_contract_names(
                short_version=is_short_member, cache=cache
            )

            response_data["members"].insert(0, fake_member)
            payment = Payment(
                mandate_ref=MandateReference(member=fake_member),
                amount=100,
                subscription_payment_range_start=(
                    today - datetime.timedelta(days=120)
                ).replace(day=1),
                subscription_payment_range_end=get_last_day_of_month(
                    today - datetime.timedelta(days=30)
                ),
            )
            response_data["payments"].insert(0, payment)
            response_data["previews_old"].insert(
                0,
                IntendedUsePatternExpander.expand_pattern_contracts(
                    pattern=pattern_old,
                    payment=payment,
                    cache=cache,
                    token_value_overrides=token_value_overrides,
                    contract_names_override=contract_names,
                ),
            )
            response_data["previews_new"].insert(
                0,
                IntendedUsePatternExpander.expand_pattern_contracts(
                    pattern=pattern_new,
                    payment=payment,
                    cache=cache,
                    token_value_overrides=token_value_overrides,
                    contract_names_override=contract_names,
                ),
            )

    @classmethod
    def _build_fake_contract_names(cls, short_version: bool, cache: dict) -> list[str]:
        product_types = sorted(
            TapirCache.get_all_product_types(cache=cache),
            key=lambda product_type: product_type.name,
        )
        if short_version:
            product_types = product_types[:1]

        contract_names = []
        for product_type in product_types:
            products = sorted(
                TapirCache.get_products_with_product_type(
                    cache=cache, product_type_id=product_type.id
                ),
                key=lambda product: (len(product.name), product.name),
            )
            if len(products) == 0:
                continue
            product = products[0] if short_version else products[-1]
            quantity = 1 if short_version else 13
            contract_names.append(
                Subscription(product=product, quantity=quantity).short_str()
            )
        return contract_names


class CreditIntendedUsePreviewJokerApiView(BaseIntendedUsePreviewApiView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: JokerCreditIntendedUsePreviewResponseSerializer},
        parameters=[
            OpenApiParameter(name="pattern_old", type=str, required=True),
            OpenApiParameter(name="pattern_new", type=str, required=True),
        ],
    )
    def get(self, request):
        pattern_old = request.query_params.get("pattern_old", "")
        pattern_new = request.query_params.get("pattern_new", "")
        cache = {}

        members_with_joker = self._get_random_members_with_joker(cache=cache)
        member_credits = [0 for _ in members_with_joker]

        response_data = {
            "previews_old": [self.EMPTY_PREVIEW for _ in members_with_joker],
            "previews_new": [self.EMPTY_PREVIEW for _ in members_with_joker],
            "error": "",
            "tokens": IntendedUseTokens.COMMON_TOKENS + IntendedUseTokens.JOKER_TOKENS,
            "credits": member_credits,
            "members": list(members_with_joker),
        }

        today = get_today(cache=cache)
        try:
            response_data["previews_old"] = [
                IntendedUsePatternExpander.expand_pattern_joker(
                    pattern=pattern_old,
                    member=member,
                    cache=cache,
                    reference_date=today,
                )
                for member in members_with_joker
            ]
            response_data["previews_new"] = [
                IntendedUsePatternExpander.expand_pattern_joker(
                    pattern=pattern_new,
                    member=member,
                    cache=cache,
                    reference_date=today,
                )
                for member in members_with_joker
            ]
            self._add_fake_data(
                response_data=response_data,
                pattern_old=pattern_old,
                pattern_new=pattern_new,
                cache=cache,
            )
        except Exception as error:
            response_data["error"] = getattr(error, "message", repr(error))

        self._finalize_previews(response_data)
        return Response(
            JokerCreditIntendedUsePreviewResponseSerializer(response_data).data
        )

    @classmethod
    def _get_random_members_with_joker(cls, cache: dict):
        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=get_today(cache=cache), cache=cache
        )
        if growing_period is None:
            return []

        members_ids_with_joker = (
            Joker.objects.filter(
                date__gte=growing_period.start_date, date__lte=growing_period.end_date
            )
            .values_list("member", flat=True)
            .distinct()
            .order_by("?")[:5]
        )

        return Member.objects.filter(id__in=members_ids_with_joker).order_by(
            "member_no"
        )

    @classmethod
    def _add_fake_data(
        cls, response_data: dict, pattern_old: str, pattern_new: str, cache: dict
    ):
        fake_members = [
            Member(first_name="John", last_name="Doe", member_no=14, id="14"),
            Member(
                first_name="Maximilian",
                last_name="Mustermann",
                member_no=123456,
                id="123456",
            ),
        ]

        today = get_today(cache=cache)

        for fake_member in fake_members:
            token_value_overrides = {
                IntendedUseTokens.NUMBER_OF_JOKERS: "3",
                IntendedUseTokens.DATES_OF_JOKERS: f"{format_date(today)} - {format_date(today + datetime.timedelta(days=13))}",
                IntendedUseTokens.VALUES_OF_JOKERS: f"{format_currency(50.42)}€ * 2",
            }

            response_data["members"].insert(0, fake_member)
            response_data["credits"].insert(0, 10)
            response_data["previews_old"].insert(
                0,
                IntendedUsePatternExpander.expand_pattern_joker(
                    pattern=pattern_old,
                    member=fake_member,
                    reference_date=today,
                    cache=cache,
                    token_value_overrides=token_value_overrides,
                ),
            )
            response_data["previews_new"].insert(
                0,
                IntendedUsePatternExpander.expand_pattern_joker(
                    pattern=pattern_new,
                    member=fake_member,
                    reference_date=today,
                    cache=cache,
                    token_value_overrides=token_value_overrides,
                ),
            )


class PaymentIntendedUsePreviewCoopSharesApiView(BaseIntendedUsePreviewApiView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: PaymentIntendedUsePreviewResponseSerializer},
        parameters=[
            OpenApiParameter(name="pattern_old", type=str, required=True),
            OpenApiParameter(name="pattern_new", type=str, required=True),
            OpenApiParameter(name="instalments", type=bool, required=False),
        ],
    )
    def get(self, request):
        pattern_old = request.query_params.get("pattern_old", "")
        pattern_new = request.query_params.get("pattern_new", "")
        instalments = request.query_params.get("instalments") == "true"
        cache = {}

        payments = self._get_random_payments(instalments=instalments)

        tokens = IntendedUseTokens.COMMON_TOKENS + IntendedUseTokens.COOP_SHARE_TOKENS
        if instalments:
            tokens = tokens + IntendedUseTokens.COOP_SHARE_INSTALMENT_TOKENS

        response_data = {
            "previews_old": [self.EMPTY_PREVIEW for _ in payments],
            "previews_new": [self.EMPTY_PREVIEW for _ in payments],
            "error": "",
            "tokens": tokens,
            "payments": payments,
            "members": [payment.mandate_ref.member for payment in payments],
        }
        try:
            response_data["previews_old"] = [
                self._build_preview(payment=payment, pattern=pattern_old, cache=cache)
                for payment in payments
            ]
            response_data["previews_new"] = [
                self._build_preview(payment=payment, pattern=pattern_new, cache=cache)
                for payment in payments
            ]
            self._add_fake_data(
                response_data=response_data,
                pattern_old=pattern_old,
                pattern_new=pattern_new,
                instalments=instalments,
                cache=cache,
            )
        except Exception as error:
            response_data["error"] = getattr(error, "message", repr(error))

        self._finalize_previews(response_data)
        return Response(PaymentIntendedUsePreviewResponseSerializer(response_data).data)

    @classmethod
    def _build_preview(cls, payment: Payment, pattern: str, cache: dict):
        return IntendedUsePatternExpander.expand_pattern_coop_shares_bought(
            pattern=pattern,
            member=payment.mandate_ref.member,
            payment=payment,
            number_of_shares=PaymentExportIntendedUseBuilder.get_number_of_coop_shares(
                payment=payment, cache=cache
            ),
            cache=cache,
        )

    @classmethod
    def _get_random_payments(cls, instalments: bool):
        return list(
            Payment.objects.filter(
                type=payments_config.PAYMENT_TYPE_COOP_SHARES,
                instalment_number__isnull=not instalments,
            )
            .select_related("mandate_ref__member", "coop_share_transaction")
            .prefetch_related("coop_share_transaction__payments")
            .order_by("?")[:5]
        )

    @classmethod
    def _add_fake_data(
        cls,
        response_data: dict,
        pattern_old: str,
        pattern_new: str,
        instalments: bool,
        cache: dict,
    ):
        fake_members = [
            Member(first_name="John", last_name="Doe", member_no=14),
            Member(first_name="Maximilian", last_name="Mustermann", member_no=123456),
        ]

        token_value_overrides = {
            IntendedUseTokens.COOP_ENTRY_DATE: format_date(get_today(cache=cache)),
            IntendedUseTokens.COOP_SHARE_VALID_AT: format_date(get_today(cache=cache)),
            IntendedUseTokens.NUMBER_OF_INSTALMENTS: "5" if instalments else "",
        }

        for fake_member in fake_members:
            response_data["members"].insert(0, fake_member)
            fake_payment = Payment(
                mandate_ref=MandateReference(
                    ref=f"{fake_member.last_name}{fake_member.first_name}/A1B2C3".upper(),
                    member=fake_member,
                ),
                amount=20 if instalments else 100,
                instalment_number=2 if instalments else None,
            )
            response_data["payments"].insert(0, fake_payment)
            number_of_shares = 1 if fake_member.first_name == "John" else 123

            response_data["previews_old"].insert(
                0,
                IntendedUsePatternExpander.expand_pattern_coop_shares_bought(
                    pattern=pattern_old,
                    member=fake_member,
                    payment=fake_payment,
                    number_of_shares=number_of_shares,
                    cache=cache,
                    token_value_overrides=token_value_overrides,
                ),
            )
            response_data["previews_new"].insert(
                0,
                IntendedUsePatternExpander.expand_pattern_coop_shares_bought(
                    pattern=pattern_new,
                    member=fake_member,
                    payment=fake_payment,
                    number_of_shares=number_of_shares,
                    cache=cache,
                    token_value_overrides=token_value_overrides,
                ),
            )


class PaymentListView(PermissionRequiredMixin, FilterView):
    """
    The list "Zahlungen" or "Auszahlungen", set by the ``kind`` of the URL.

    A transaction groups the payments of one export, this list shows the individual payments and
    credit payouts, so that an administrator coming from an invoice can see what stands behind a
    position: the invoice is only a snapshot, the payments are the source. A credit appears as its
    payout Payment, enriched with the credit's purpose and comment; the credit actions operate on
    that MemberCredit. The two finance tabs split this list: "Zahlungen" shows the direct debits,
    "Auszahlungen" only the credit payouts, each with its own columns and sums.
    """

    permission_required = Permission.Payments.VIEW
    template_name = "payments/payment_list.html"
    filterset_class = MemberPaymentFilter
    paginate_by = 50
    model = Payment
    # "payments" (direct debits) or "payouts" (credit payouts); set by the tab URL.
    kind = "payments"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cache = {}

    def get_queryset(self):
        queryset = (
            Payment.objects.annotate(
                # The invoice number of the payment, for the "#" sort. A payment is billed by at
                # most one invoice, so the minimum is the number or NULL.
                invoice_number=Min("invoice_items__invoice__number"),
            ).select_related("mandate_ref__member", "transaction", "pickup_location")
            # The invoice of a payment, if it has one: a payment is billed by at most one invoice.
            .prefetch_related(
                "invoice_items__invoice", "member_credit__invoice_items__invoice"
            )
        )
        if self.kind == "payouts":
            queryset = queryset.filter(type=PAYMENT_TYPE_CREDIT_PAYOUT)
        else:
            queryset = queryset.exclude(type=PAYMENT_TYPE_CREDIT_PAYOUT)
        return queryset.order_by("-due_date", "type")

    def get(self, request, *args, **kwargs):
        self.filterset = self.filterset_class(
            request.GET,
            queryset=self.get_queryset(),
            request=request,
            kind=self.kind,
        )
        if (
            not self.filterset.is_bound
            or self.filterset.is_valid()
            or not self.get_strict()
        ):
            self.object_list = self.filterset.qs
        else:
            self.object_list = self.filterset.queryset.none()
        ordering = request.GET.get("o", "")
        if ordering.lstrip("-") in PAYMENT_COMPUTED_ORDERINGS:
            self.object_list = self._sort_by_computed_ordering(
                payments=list(self.object_list), ordering=ordering
            )
        # The filter form needs ``filter`` in the context: ``BaseFilterView.get`` passes it as a
        # keyword, and the generic template renders the form (including the ``o`` sort field) from
        # it. Without it the sorting script has no ``id_o`` to write to.
        return self.render_to_response(
            self.get_context_data(filter=self.filterset, object_list=self.object_list)
        )

    def _sort_by_computed_ordering(self, payments: list[Payment], ordering: str):
        """Sort the amount columns that exist only in the view, before pagination.

        ``invoice_total``, ``credit_total`` and the first credit note number are computed from the
        invoice items; SQL cannot order by them without duplicating the document rules. The
        filtered list is therefore materialized once for these sorts only.
        """
        descending = ordering.startswith("-")
        field = ordering.lstrip("-")

        def sort_key(payment: Payment):
            values = self._get_amount_values(payment=payment)
            value = values[field]
            return value.casefold() if isinstance(value, str) else value

        return sorted(payments, key=sort_key, reverse=descending)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        queryset = self.filterset.qs
        context["kind"] = self.kind
        context["payment_count"] = queryset.count()
        context["payment_sum"] = (
            queryset.exclude(type=PAYMENT_TYPE_CREDIT_PAYOUT).aggregate(
                total=Sum("amount")
            )["total"]
            or 0
        )
        context["payout_sum"] = abs(
            queryset.filter(type=PAYMENT_TYPE_CREDIT_PAYOUT).aggregate(
                total=Sum("amount")
            )["total"]
            or 0
        )

        query_dict = parse_qs(self.request.GET.urlencode())
        query_dict.pop("page", None)
        context["filter_query"] = urlencode(query_dict, doseq=True)
        # The generic filter template hides fields via ``hide_filter_fields``; an undefined variable
        # would be falsy there and drop every field from the form, so the payment list defines it
        # as an empty list (it shows all filters).
        context["hide_filter_fields"] = []
        # The generic filter template renders the status help next to the status filter field; the
        # status column header carries the same explanation as a tooltip.
        context["status_filter_help"] = _(
            "Offen – noch nicht an die Bank gemeldet. An Bank gemeldet – die Zahlung ist Teil "
            "eines bereits erstellten Exports (Lastschrift oder Überweisung). Bezahlt – der "
            "Einzug ist erfolgt bzw. die Auszahlung wurde als bezahlt markiert."
        )
        # The contracts column links to the contract list filtered by member, period and type.
        context["contracts_column_help"] = _(
            "Zeigt die Verträge, aus denen diese Zahlung entsteht: Der Link öffnet die "
            "Vertragsliste gefiltert nach Mitglied, Vertragsperiode und Produkttyp. Bei "
            "Auszahlungen von Gutschriften und bei Positionen ohne Produktvertrag steht „–“."
        )
        # The heading carries the list explanation instead of the former help modal.
        if self.kind == "payouts":
            context["list_help"] = _(
                "Die Liste zeigt die Auszahlungen von Gutschriften: Mitglied, Fälligkeit, "
                "Export-Monat, Zeitraum, Verwendungszweck, Auszahlungsbetrag und Status. Eine "
                "Gutschrift wird dem Mitglied als Auszahlung ausgezahlt. Hier lassen sich "
                "Gutschriften erstellen, bearbeiten, löschen und als bezahlt markieren. Status: "
                "Offen = noch nicht an die Bank gemeldet; An Bank gemeldet = Teil eines "
                "erstellten Exports; Bezahlt = Auszahlung als bezahlt markiert."
            )
        else:
            context["list_help"] = _(
                "Die Liste zeigt die einzelnen Zahlungen, aus denen die Rechnungen gebaut "
                "werden: Mitglied, Fälligkeit, Export-Monat, Zeitraum, Zahlungstyp, "
                "Verwendungszweck, Rechnungs-/Gutschriftsnummer, Betrag und Status. Die Zahlung "
                "ist die Quelle, die Rechnung nur ein Schnappschuss der Positionen zum "
                "Erstellungszeitpunkt. Status: Offen = noch nicht an die Bank gemeldet; An Bank "
                "gemeldet = Teil eines erstellten Exports; Bezahlt = Einzug erfolgt."
            )
        # While invoicing is off there are no invoices: the document columns are not shown then.
        context["invoices_enabled"] = bool(
            get_parameter_value(key=ParameterKeys.INVOICE_ENABLED, cache=self.cache)
        )
        context["members"] = self.filterset.filters["member"].queryset
        context["today"] = get_today(cache=self.cache).isoformat()

        payments = list(context["object_list"])
        product_type_ids_by_name = self._get_product_type_ids_by_name(payments=payments)
        context["payment_rows"] = [
            self._build_payment_row(
                payment=payment,
                product_type_ids_by_name=product_type_ids_by_name,
                cache=self.cache,
            )
            for payment in payments
        ]

        return context

    @staticmethod
    def _get_invoices(payment: Payment):
        """All normal invoices that bill this payment (a split can produce two)."""
        invoices = {
            item.invoice
            for item in payment.invoice_items.all()
            if item.invoice.document_type == INVOICE_DOCUMENT_TYPE_INVOICE
        }
        return sorted(invoices, key=lambda invoice: invoice.number or "")

    @classmethod
    def _get_invoice(cls, payment: Payment):
        """The first invoice that bills this payment; a payout only has its credit note."""
        invoices = cls._get_invoices(payment=payment)
        return invoices[0] if invoices else None

    @classmethod
    def _get_amount_values(cls, payment: Payment) -> dict:
        """The invoice and credit note amounts the payment list shows and sorts by."""
        invoice_items = list(payment.invoice_items.all())
        normal_items = [
            item
            for item in invoice_items
            if item.invoice.document_type == INVOICE_DOCUMENT_TYPE_INVOICE
        ]
        credit_note_items = [
            item
            for item in invoice_items
            if item.invoice.document_type == INVOICE_DOCUMENT_TYPE_CREDIT_NOTE
        ]
        invoice_total = sum(
            (item.amount_gross for item in normal_items), start=Decimal(0)
        )
        if payment.type == PAYMENT_TYPE_CREDIT_PAYOUT and not credit_note_items:
            credit_total = abs(payment.amount)
        else:
            # The credit note positions are negative; the list shows the refund as a positive
            # amount.
            credit_total = abs(
                sum((item.amount_gross for item in credit_note_items), start=Decimal(0))
            )
        credit_notes = sorted(
            {item.invoice for item in credit_note_items},
            key=lambda credit_note: credit_note.number or "",
        )
        return {
            "invoice_total": invoice_total,
            "credit_total": credit_total,
            "credit_note_number": (
                credit_notes[0].number or "" if credit_notes else ""
            ),
            "credit_notes": credit_notes,
        }

    @classmethod
    def _build_payment_row(
        cls, payment: Payment, product_type_ids_by_name: dict, cache: dict
    ) -> dict:
        amounts = cls._get_amount_values(payment=payment)
        is_payout = payment.type == PAYMENT_TYPE_CREDIT_PAYOUT
        credit = getattr(payment, "member_credit", None) if is_payout else None
        contract_link = (
            None
            if is_payout
            else cls._build_contract_link(
                payment=payment,
                product_type_ids_by_name=product_type_ids_by_name,
                cache=cache,
            )
        )
        return {
            "payment": payment,
            "type_label": get_payment_type_label(payment.type),
            "invoice": cls._get_invoice(payment=payment),
            "invoices": cls._get_invoices(payment=payment),
            "invoice_total": amounts["invoice_total"],
            "credit_total": amounts["credit_total"],
            # The GU documents of the credits that reduced this payment: the deduction is visible
            # next to the invoice, which bills the full price.
            "credit_notes": amounts["credit_notes"],
            "credit": credit,
            "is_payout": is_payout,
            "purpose": (
                ""
                if credit is None or credit.purpose == MemberCredit.PLACEHOLDER_PURPOSE
                else credit.purpose
            ),
            "comment": credit.comment if credit else "",
            "contract_links": [contract_link] if contract_link else [],
        }

    @staticmethod
    def _get_product_type_ids_by_name(payments: list[Payment]) -> dict:
        """
        A product contract carries the product type name as its payment type.

        Resolved once per page instead of once per row, and only for the types that occur.
        """
        payment_types = {payment.type for payment in payments if payment.type}
        if not payment_types:
            return {}
        return {
            product_type.name: product_type.id
            for product_type in ProductType.objects.filter(name__in=payment_types)
        }

    @classmethod
    def _build_contract_link(
        cls, payment: Payment, product_type_ids_by_name: dict, cache: dict
    ) -> dict | None:
        """The contracts behind this payment, filtered by member, growing period and product type."""
        if payment.type == PAYMENT_TYPE_CREDIT_PAYOUT:
            return None

        product_type_id = product_type_ids_by_name.get(payment.type, "")
        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=payment.subscription_payment_range_start or payment.due_date,
            cache=cache,
        )
        parameters = {
            "member": payment.mandate_ref.member_id,
            "period": growing_period.id if growing_period else "",
            "product__type": product_type_id,
            "o": "",
        }
        return {
            "label": payment.type if product_type_id else None,
            "url": f"{reverse('wirgarten:subscription_list')}?{urlencode(parameters)}",
        }


class PaymentTransactionsListView(PermissionRequiredMixin, TemplateView):
    permission_required = Permission.Coop.MANAGE
    template_name = "payments/payment_transactions_list_view.html"
    # "direct_debit" (SEPA direct debits, PAIN 008) or "payout" (transfers, PAIN 001); set by the
    # tab URL. The two export tabs are separate pages with their own list.
    kind = "direct_debit"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["kind"] = self.kind
        context["payment_export_exclusion_enabled"] = get_parameter_value(
            key=ParameterKeys.PAYMENT_EXPORT_EXCLUSION_ENABLED, cache={}
        )
        context["invoices_enabled"] = bool(
            get_parameter_value(key=ParameterKeys.INVOICE_ENABLED, cache={})
        )
        # "Zahlungen neu erzeugen" is a development tool; only the debug instance offers it.
        context["debug"] = settings.DEBUG
        return context


class PaymentTransactionViewSet(ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]
    queryset = PaymentTransaction.objects.order_by("-month", "type")
    serializer_class = PaymentTransactionSerializer
    pagination_class = LimitOffsetPagination

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="kind",
                type=str,
                required=False,
                description=(
                    'Filter the transactions of one export type: "direct_debit" for the '
                    'SEPA direct debits, "payout" for the credit payouts (transfers).'
                ),
            )
        ]
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    def get_queryset(self):
        queryset = super().get_queryset()
        kind = self.request.query_params.get("kind")
        if kind == "payout":
            queryset = queryset.filter(type=PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT)
        elif kind == "direct_debit":
            queryset = queryset.exclude(type=PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT)
        return queryset


class PaymentTransactionDetailsView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: PaymentTransactionDetailsSerializer},
        parameters=[OpenApiParameter(name="transaction_id", type=str, required=True)],
    )
    def get(self, request):
        transaction = get_object_or_404(
            PaymentTransaction, id=request.query_params["transaction_id"]
        )
        cache = {}

        payments = transaction.payment_set.select_related(
            "mandate_ref__member", "coop_share_transaction"
        ).prefetch_related("coop_share_transaction__payments", "member_credit")

        payments_by_mandate_ref = {}
        members_by_mandate_ref = {}

        for payment in payments:
            payments_by_mandate_ref.setdefault(payment.mandate_ref.ref, []).append(
                payment
            )
            members_by_mandate_ref.setdefault(
                payment.mandate_ref.ref, payment.mandate_ref.member
            )

        intended_use_by_mandate_ref = self._build_intended_uses(
            transaction=transaction,
            payments_by_mandate_ref=payments_by_mandate_ref,
            members_by_mandate_ref=members_by_mandate_ref,
            cache=cache,
        )

        return Response(
            PaymentTransactionDetailsSerializer(
                {
                    "payments_by_mandate_ref": {
                        mandate_ref: {"payments": payments}
                        for mandate_ref, payments in payments_by_mandate_ref.items()
                    },
                    "members_by_mandate_ref": members_by_mandate_ref,
                    "intended_use_by_mandate_ref": intended_use_by_mandate_ref,
                },
                context={"cache": cache},
            ).data
        )

    @classmethod
    def _build_intended_uses(
        cls,
        transaction,
        payments_by_mandate_ref: dict,
        members_by_mandate_ref: dict,
        cache: dict,
    ) -> dict:
        intended_use_by_mandate_ref = {}
        for mandate_ref in list(payments_by_mandate_ref.keys()):
            keep, intended_use = cls._build_intended_use(
                transaction=transaction,
                mandate_ref=mandate_ref,
                payments=payments_by_mandate_ref[mandate_ref],
                cache=cache,
            )
            if not keep:
                del payments_by_mandate_ref[mandate_ref]
                del members_by_mandate_ref[mandate_ref]
                continue
            if intended_use is not None:
                intended_use_by_mandate_ref[mandate_ref] = intended_use
        return intended_use_by_mandate_ref

    @classmethod
    def _build_intended_use(cls, transaction, mandate_ref, payments: list, cache: dict):
        if transaction.type == payments_config.PAYMENT_TRANSACTION_TYPE_CREDIT_PAYOUT:
            combined = PaymentExportBuilder.combine_payout_payments_by_mandate_ref(
                payments=payments
            )
            if mandate_ref not in combined:
                return False, None
            return True, PaymentExportIntendedUseBuilder.build_intended_use(
                payment=combined[mandate_ref],
                is_contracts=False,
                cache=cache,
                is_payout=True,
            )
        if transaction.type in payments_config.ONE_OFF_TRANSACTION_TYPES:
            return True, PaymentExportIntendedUseBuilder.build_intended_use(
                payment=payments[0], is_contracts=False, cache=cache
            )
        exported_payments = [
            payment for payment in payments if not payment.excluded_from_export
        ]
        combined = PaymentExportBuilder.combine_contract_payments_by_mandate_ref(
            payments=exported_payments
        )
        if mandate_ref not in combined:
            # A negative sum has no intended use and is dropped. If payments were excluded from
            # the export, the mandate stays in the list without an intended use.
            return len(exported_payments) != len(payments), None
        return True, PaymentExportIntendedUseBuilder.build_intended_use(
            payment=combined[mandate_ref], is_contracts=True, cache=cache
        )


class RebuildSubscriptionPaymentsApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: OrderConfirmationResponseSerializer},
        parameters=[
            OpenApiParameter(name="from", type=OpenApiTypes.DATE, required=True)
        ],
    )
    def post(self, request: Request):
        cache = {}
        from_date_string = request.query_params.get("from")
        from_date = datetime.datetime.strptime(from_date_string, "%Y-%m-%d").date()

        try:
            with transaction.atomic():
                errors = SubscriptionPaymentsRebuilder.rebuild_subscription_payments(
                    from_date=from_date, cache=cache
                )
        except Pain008XmlGenericException as error:
            return Response(
                OrderConfirmationResponseSerializer(
                    {"order_confirmed": False, "error": error.message}
                ).data
            )

        if len(errors) > 0:
            return Response(
                OrderConfirmationResponseSerializer(
                    {
                        "order_confirmed": False,
                        "error": f"Die Lastschriften konnten neu erzeugt werden, es sind aber folgenden Fehler aufgetreten. Die betroffene Mitglieder sind nicht in der neue Dateien enthalten. {", ".join(sorted(errors))}",
                    }
                ).data
            )

        return Response(
            OrderConfirmationResponseSerializer(
                {"order_confirmed": True, "error": None}
            ).data
        )


class MembersNeedingBankingDataApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(responses={200: MemberNeedingBankingDataSerializer(many=True)})
    def get(self, request: Request):
        members = Member.objects.needing_banking_data().order_by(
            "member_no", "last_name"
        )
        return Response(MemberNeedingBankingDataSerializer(members, many=True).data)


class MembersNeedingBankingDataForRebuildApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: MemberNeedingBankingDataSerializer(many=True)},
        parameters=[
            OpenApiParameter(name="from", type=OpenApiTypes.DATE, required=True)
        ],
    )
    def get(self, request: Request):
        cache = {}
        from_date = datetime.datetime.strptime(
            request.query_params["from"], "%Y-%m-%d"
        ).date()

        member_ids = (
            Payment.objects.exclude(type__in=payments_config.ONE_OFF_TRANSACTION_TYPES)
            .filter(
                transaction__month__gte=from_date.replace(day=1),
                transaction__month__lte=get_today(cache=cache),
            )
            .values_list("mandate_ref__member_id", flat=True)
            .distinct()
        )

        members = (
            Member.objects.filter(id__in=member_ids)
            .needing_banking_data()
            .order_by("member_no", "last_name")
        )
        return Response(MemberNeedingBankingDataSerializer(members, many=True).data)


class PaymentExportExclusionPeriodApiView(APIView):
    permission_classes = [
        permissions.IsAuthenticated,
        HasCoopManagePermission,
        IsPaymentExportExclusionEnabled,
    ]

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: PaymentExportExclusionPeriodSerializer(many=True)},
        parameters=[OpenApiParameter(name="member_id", type=str)],
    )
    def get(self, request):
        member = get_object_or_404(Member, id=request.query_params.get("member_id"))
        periods = PaymentExportExclusionPeriod.objects.filter(member=member).order_by(
            "start_date"
        )
        return Response(PaymentExportExclusionPeriodSerializer(periods, many=True).data)

    @extend_schema(
        responses={200: OrderConfirmationResponseSerializer},
        request=PaymentExportExclusionPeriodCreateRequestSerializer,
    )
    def post(self, request):
        serializer = PaymentExportExclusionPeriodCreateRequestSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)
        member = get_object_or_404(Member, id=serializer.validated_data["member_id"])
        start_date = serializer.validated_data["start_date"]
        end_date = serializer.validated_data["end_date"]

        try:
            PaymentExportExclusionPeriodValidator.validate(
                member_id=member.id,
                start_date=start_date,
                end_date=end_date,
                period_id_being_edited=None,
                cache=self.cache,
            )
        except ValidationError as error:
            return Response(
                OrderConfirmationResponseSerializer(
                    {"order_confirmed": False, "error": error.message}
                ).data
            )

        with transaction.atomic():
            period = PaymentExportExclusionPeriod.objects.create(
                member=member,
                start_date=start_date,
                end_date=end_date,
                comment=serializer.validated_data["comment"],
            )
            PaymentExportExclusionPeriodCreatedLogEntry().populate(
                model=period, user=member, actor=request.user
            ).save()

        return Response(
            OrderConfirmationResponseSerializer(
                {"order_confirmed": True, "error": None}
            ).data
        )

    @extend_schema(
        responses={200: OrderConfirmationResponseSerializer},
        request=PaymentExportExclusionPeriodUpdateRequestSerializer,
    )
    def put(self, request):
        serializer = PaymentExportExclusionPeriodUpdateRequestSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)
        period = get_object_or_404(
            PaymentExportExclusionPeriod, id=serializer.validated_data["period_id"]
        )

        start_date = serializer.validated_data["start_date"]
        end_date = serializer.validated_data["end_date"]

        try:
            PaymentExportExclusionPeriodValidator.validate(
                member_id=period.member_id,
                start_date=start_date,
                end_date=end_date,
                period_id_being_edited=period.id,
                cache=self.cache,
            )
        except ValidationError as error:
            return Response(
                OrderConfirmationResponseSerializer(
                    {"order_confirmed": False, "error": error.message}
                ).data
            )

        with transaction.atomic():
            period_before = freeze_for_log(period)
            period.start_date = start_date
            period.end_date = end_date
            period.comment = serializer.validated_data["comment"]
            period.save()
            PaymentExportExclusionPeriodUpdatedLogEntry().populate(
                old_frozen=period_before,
                new_model=period,
                user=period.member,
                actor=request.user,
            ).save()

        return Response(
            OrderConfirmationResponseSerializer(
                {"order_confirmed": True, "error": None}
            ).data
        )

    @extend_schema(
        responses={200: str},
        parameters=[OpenApiParameter(name="period_id", type=str)],
    )
    def delete(self, request):
        period = get_object_or_404(
            PaymentExportExclusionPeriod, id=request.query_params.get("period_id")
        )

        with transaction.atomic():
            PaymentExportExclusionPeriodDeletedLogEntry().populate(
                model=period, user=period.member, actor=request.user
            ).save()
            period.delete()

        return Response("OK")


class PaymentExportExclusionPeriodOverviewApiView(APIView):
    permission_classes = [
        permissions.IsAuthenticated,
        HasCoopManagePermission,
        IsPaymentExportExclusionEnabled,
    ]
    pagination_class = LimitOffsetPagination

    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        responses={200: PaymentExportExclusionPeriodOverviewSerializer(many=True)},
        parameters=[
            OpenApiParameter(name="limit", type=int, required=True),
            OpenApiParameter(name="offset", type=int, required=True),
            OpenApiParameter(name="include_expired", type=bool, required=False),
        ],
    )
    def get(self, request):
        today = get_today(cache=self.cache)
        periods = PaymentExportExclusionPeriod.objects.select_related(
            "member"
        ).order_by("start_date", "member__last_name", "member__first_name", "id")
        if request.query_params.get("include_expired") != "true":
            periods = periods.filter(Q(end_date__isnull=True) | Q(end_date__gte=today))

        pagination = self.pagination_class()
        page = pagination.paginate_queryset(periods, request)
        return pagination.get_paginated_response(
            PaymentExportExclusionPeriodOverviewSerializer(
                page, many=True, context={"today": today}
            ).data
        )
