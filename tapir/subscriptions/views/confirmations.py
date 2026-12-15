from dataclasses import dataclass, field
from datetime import timedelta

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


@dataclass
class ProductTypeSubscriptionChange:
    product_type: ProductType
    subscription_cancellations: list[Subscription] = field(default_factory=list)
    subscription_creations: list[Subscription] = field(default_factory=list)


@dataclass
class ClassifiedSubscriptionChanges:
    creations: list[Subscription] = field(default_factory=list)
    cancellations: list[Subscription] = field(default_factory=list)
    changes: list[ProductTypeSubscriptionChange] = field(default_factory=list)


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
            self._build_data_to_confirm_for_member(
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
    def _build_data_to_confirm_for_member(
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

        classified_changes = cls._classify_changes(pending_changes)

        cancellation_types = []
        show_warning = False
        for cancellation in classified_changes.cancellations:
            cancellation_type, cancellation_shows_warning = cls._get_cancellation_type(
                cancellation, cache=cache
            )
            show_warning = show_warning or cancellation_shows_warning
            cancellation_types.append(cancellation_type)

        return {
            "member": member,
            "member_profile_url": reverse("wirgarten:member_detail", args=[member.id]),
            "pickup_location": pickup_location,
            "subscription_cancellations": classified_changes.cancellations,
            "cancellation_types": cancellation_types,
            "show_warning": show_warning,
            "subscription_creations": classified_changes.creations,
            "subscription_changes": classified_changes.changes,
            "subscription_deletions": pending_changes.subscription_deletions,
            "share_purchases": pending_changes.share_purchases,
            "solidarity_contributions": pending_changes.solidarity_contributions,
            "fingerprint": UnconfirmedChangesProvider.build_fingerprint(
                pending_changes
            ),
        }

    @staticmethod
    def _classify_changes(
        pending_changes: MemberPendingChanges,
    ) -> ClassifiedSubscriptionChanges:
        changes_by_product_type: dict[ProductType, ProductTypeSubscriptionChange] = {}
        for subscription in pending_changes.subscription_creations:
            changes_by_product_type.setdefault(
                subscription.product.type,
                ProductTypeSubscriptionChange(product_type=subscription.product.type),
            ).subscription_creations.append(subscription)
        for subscription in pending_changes.subscription_cancellations:
            changes_by_product_type.setdefault(
                subscription.product.type,
                ProductTypeSubscriptionChange(product_type=subscription.product.type),
            ).subscription_cancellations.append(subscription)

        classified_changes = ClassifiedSubscriptionChanges()
        for change in changes_by_product_type.values():
            creation_start_dates = {
                creation.start_date for creation in change.subscription_creations
            }
            cancellation_end_dates = {
                cancellation.end_date
                for cancellation in change.subscription_cancellations
            }
            linked_change = ProductTypeSubscriptionChange(
                product_type=change.product_type
            )
            for creation in change.subscription_creations:
                if creation.start_date - timedelta(days=1) in cancellation_end_dates:
                    linked_change.subscription_creations.append(creation)
                else:
                    classified_changes.creations.append(creation)
            for cancellation in change.subscription_cancellations:
                if cancellation.end_date + timedelta(days=1) in creation_start_dates:
                    linked_change.subscription_cancellations.append(cancellation)
                else:
                    classified_changes.cancellations.append(cancellation)
            if len(linked_change.subscription_creations) > 0:
                classified_changes.changes.append(linked_change)
        return classified_changes

    @staticmethod
    def _get_cancellation_type(subscription: Subscription, cache: dict):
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


class PendingChangesDecisionApiView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    @staticmethod
    def _get_selected_pending_changes(
        selections: list[dict],
    ) -> list[MemberPendingChanges]:
        selected_fingerprints = {
            selection["member_id"]: selection["fingerprint"] for selection in selections
        }
        pending_changes_by_member = (
            UnconfirmedChangesProvider.get_pending_changes_by_member(
                member_ids=set(selected_fingerprints.keys())
            )
        )
        MemberChangesSelectionValidator.validate_fingerprints(
            selected_fingerprints=selected_fingerprints,
            pending_changes_by_member=pending_changes_by_member,
        )
        return list(pending_changes_by_member.values())


class ConfirmMemberChangesApiView(PendingChangesDecisionApiView):
    @extend_schema(
        responses={200: str, 409: str},
        request=ConfirmMemberChangesRequestSerializer,
    )
    @transaction.atomic
    def post(self, request: Request):
        serializer = ConfirmMemberChangesRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            pending_changes = self._get_selected_pending_changes(
                selections=serializer.validated_data["members"]
            )
        except ValidationError as error:
            return Response(error.message, status=status.HTTP_409_CONFLICT)

        PendingChangesDecisionManager.confirm(pending_changes=pending_changes, cache={})

        return Response("OK", status=status.HTTP_200_OK)


class RevokeMemberChangesApiView(PendingChangesDecisionApiView):
    @extend_schema(
        responses={200: str, 400: str, 409: str},
        request=RevokeMemberChangesRequestSerializer,
    )
    @transaction.atomic
    def post(self, request: Request):
        serializer = RevokeMemberChangesRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            pending_changes = self._get_selected_pending_changes(
                selections=serializer.validated_data["members"]
            )
        except ValidationError as error:
            return Response(error.message, status=status.HTTP_409_CONFLICT)

        cache = {}
        try:
            MemberChangesSelectionValidator.validate_revocable(
                pending_changes=pending_changes, cache=cache
            )
        except ValidationError as error:
            return Response(error.message, status=status.HTTP_400_BAD_REQUEST)

        PendingChangesDecisionManager.revoke(
            pending_changes=pending_changes,
            put_on_waiting_list=serializer.validated_data["put_on_waiting_list"],
            actor=request.user,
            cache=cache,
        )

        return Response("OK", status=status.HTTP_200_OK)
