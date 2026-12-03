from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse
from drf_spectacular.utils import extend_schema
from rest_framework import status, permissions
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from tapir.generic_exports.permissions import HasCoopManagePermission
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.subscriptions.serializers import (
    MemberDataToConfirmSerializer,
    ConfirmMemberChangesRequestSerializer,
    RevokeMemberChangesRequestSerializer,
)
from tapir.subscriptions.services.member_changes_selection_validator import (
    MemberChangesSelectionValidator,
)
from tapir.subscriptions.services.pending_changes_decision_manager import (
    PendingChangesDecisionManager,
)
from tapir.subscriptions.services.trial_period_manager import TrialPeriodManager
from tapir.subscriptions.services.unconfirmed_changes_provider import (
    UnconfirmedChangesProvider,
    MemberPendingChanges,
)
from tapir.utils.services.tapir_cache import TapirCache
from tapir.wirgarten.models import (
    Subscription,
    ProductType,
)
from tapir.wirgarten.utils import get_today


class MemberDataToConfirmApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: MemberDataToConfirmSerializer(many=True)},
    )
    def get(self, request):
        cache = {}
        pending_changes_by_member = (
            UnconfirmedChangesProvider.get_pending_changes_by_member(member_ids=None)
        )
        member_data_to_confirm = [
            self.build_data_to_confirm_for_member(
                pending_changes=pending_changes, cache=cache
            )
            for pending_changes in pending_changes_by_member.values()
        ]
        data = MemberDataToConfirmSerializer(
            member_data_to_confirm,
            many=True,
            context={"cache": cache},
        ).data

        return Response(data)

    @classmethod
    def build_data_to_confirm_for_member(
        cls,
        pending_changes: MemberPendingChanges,
        cache: dict,
    ) -> dict:
        member = pending_changes.member
        pickup_location_id = (
            MemberPickupLocationGetter.get_member_pickup_location_id_from_cache(
                member.id, reference_date=get_today(cache=cache), cache=cache
            )
        )

        pickup_location = None
        if pickup_location_id is not None:
            pickup_location = TapirCache.get_pickup_location_by_id(
                cache=cache, pickup_location_id=pickup_location_id
            )

        classified_changes = cls.classify_changes(pending_changes)

        cancellation_types = []
        show_warning = False
        for cancellation in classified_changes["cancellations"]:
            cancellation_type, cancellation_shows_warning = cls.get_cancellation_type(
                cancellation, cache=cache
            )
            show_warning = show_warning or cancellation_shows_warning
            cancellation_types.append(cancellation_type)

        return {
            "member": member,
            "member_profile_url": reverse("wirgarten:member_detail", args=[member.id]),
            "pickup_location": pickup_location,
            "subscription_cancellations": classified_changes["cancellations"],
            "cancellation_types": cancellation_types,
            "show_warning": show_warning,
            "subscription_creations": classified_changes["creations"],
            "subscription_changes": classified_changes["changes"],
            "subscriptions_deleted": pending_changes.subscription_deletions,
            "share_purchases": pending_changes.share_purchases,
            "solidarity_contributions": pending_changes.solidarity_contributions,
            "fingerprint": UnconfirmedChangesProvider.build_fingerprint(
                pending_changes
            ),
        }

    @classmethod
    def classify_changes(cls, pending_changes: MemberPendingChanges) -> dict:
        changes_by_product_type: dict[ProductType, dict[str, list[Subscription]]] = {}
        for subscription in pending_changes.subscription_creations:
            changes_by_product_type.setdefault(
                subscription.product.type, {"creations": [], "cancellations": []}
            )["creations"].append(subscription)
        for subscription in pending_changes.subscription_cancellations:
            changes_by_product_type.setdefault(
                subscription.product.type, {"creations": [], "cancellations": []}
            )["cancellations"].append(subscription)

        creations = []
        cancellations = []
        changes = []

        for (
            product_type,
            changes_for_this_product_type,
        ) in changes_by_product_type.items():
            creations_for_this_product_type = changes_for_this_product_type["creations"]
            cancellations_for_this_product_type = changes_for_this_product_type[
                "cancellations"
            ]

            if len(cancellations_for_this_product_type) == 0:
                creations.extend(creations_for_this_product_type)
                continue

            if len(creations_for_this_product_type) == 0:
                cancellations.extend(cancellations_for_this_product_type)
                continue

            changes.append(
                {
                    "product_type": product_type,
                    "subscription_cancellations": cancellations_for_this_product_type,
                    "subscription_creations": creations_for_this_product_type,
                }
            )
        return {
            "cancellations": cancellations,
            "changes": changes,
            "creations": creations,
        }

    @staticmethod
    def get_cancellation_type(subscription: Subscription, cache: dict):
        cancellation_type = "Reguläre Kündigung"
        show_warning = False
        growing_period = TapirCache.get_growing_period_at_date(
            reference_date=subscription.end_date, cache=cache
        )
        if growing_period.end_date > subscription.end_date:
            cancellation_type = "Unterjährige Kündigung"
            show_warning = True
        if TrialPeriodManager.is_contract_in_trial(
            contract=subscription,
            reference_date=subscription.cancellation_ts.date(),
            cache=cache,
        ):
            cancellation_type = "Kündigung in der Probezeit"
            show_warning = False

        return cancellation_type, show_warning


class ConfirmMemberChangesApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: str, 409: str},
        request=ConfirmMemberChangesRequestSerializer,
    )
    @transaction.atomic
    def post(self, request: Request):
        serializer = ConfirmMemberChangesRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        cache = {}
        selected_fingerprints = {
            selection["member_id"]: selection["fingerprint"]
            for selection in serializer.validated_data["members"]
        }
        pending_changes_by_member = (
            UnconfirmedChangesProvider.get_pending_changes_by_member(
                member_ids=set(selected_fingerprints.keys())
            )
        )

        try:
            MemberChangesSelectionValidator.validate_fingerprints(
                selected_fingerprints=selected_fingerprints,
                pending_changes_by_member=pending_changes_by_member,
            )
        except ValidationError as error:
            return Response(error.message, status=status.HTTP_409_CONFLICT)

        PendingChangesDecisionManager.confirm(
            pending_changes=list(pending_changes_by_member.values()), cache=cache
        )

        return Response("OK", status=status.HTTP_200_OK)


class RevokeMemberChangesApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @extend_schema(
        responses={200: str, 400: str, 409: str},
        request=RevokeMemberChangesRequestSerializer,
    )
    @transaction.atomic
    def post(self, request: Request):
        serializer = RevokeMemberChangesRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        cache = {}
        selected_fingerprints = {
            selection["member_id"]: selection["fingerprint"]
            for selection in serializer.validated_data["members"]
        }
        pending_changes_by_member = (
            UnconfirmedChangesProvider.get_pending_changes_by_member(
                member_ids=set(selected_fingerprints.keys())
            )
        )

        try:
            MemberChangesSelectionValidator.validate_fingerprints(
                selected_fingerprints=selected_fingerprints,
                pending_changes_by_member=pending_changes_by_member,
            )
        except ValidationError as error:
            return Response(error.message, status=status.HTTP_409_CONFLICT)

        try:
            MemberChangesSelectionValidator.validate_revocable(
                pending_changes=list(pending_changes_by_member.values()), cache=cache
            )
        except ValidationError as error:
            return Response(error.message, status=status.HTTP_400_BAD_REQUEST)

        PendingChangesDecisionManager.revoke(
            pending_changes=list(pending_changes_by_member.values()),
            put_on_waiting_list=serializer.validated_data["put_on_waiting_list"],
            actor=request.user,
            cache=cache,
        )

        return Response("OK", status=status.HTTP_200_OK)
