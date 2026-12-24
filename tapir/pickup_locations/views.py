import datetime
import locale

from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, OpenApiParameter, inline_serializer
from rest_framework import status, viewsets, permissions, serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from tapir.configuration.parameter import get_parameter_value
from tapir.generic_exports.permissions import HasCoopManagePermission
from tapir.pickup_locations.models import PickupLocationDeliveryCharge
from tapir.pickup_locations.serializers import (
    ChangeMemberPickupLocationRequestSerializer,
    DeliveryAddressSerializer,
    MemberDeliveryAddressSerializer,
    MemberPickupLocationChangeDateSerializer,
    PickupLocationCapacitiesSerializer,
    PickupLocationCapacityEvolutionSerializer,
    PickupLocationDeliveryChargeCreateRequestSerializer,
    PickupLocationDeliveryChargesResponseSerializer,
    PublicPickupLocationSerializer,
    PickupLocationCapacityCheckResponseSerializer,
    PickupLocationCapacityCheckRequestSerializer,
    PickupLocationSerializer,
    PickupLocationSaveRequestSerializer,
    LocationRouteSerializer,
)
from tapir.pickup_locations.services.home_delivery_address_validator import (
    HomeDeliveryAddressValidator,
)
from tapir.pickup_locations.services.member_delivery_address_getter import (
    DeliveryAddressInput,
)
from tapir.pickup_locations.services.member_delivery_address_setter import (
    MemberDeliveryAddressSetter,
)
from tapir.pickup_locations.services.member_pickup_location_getter import (
    MemberPickupLocationGetter,
)
from tapir.pickup_locations.services.member_pickup_location_setter import (
    MemberPickupLocationSetter,
)
from tapir.pickup_locations.services.pickup_location_active_filter import (
    PickupLocationActiveFilter,
)
from tapir.pickup_locations.services.pickup_location_capacity_general_checker import (
    PickupLocationCapacityGeneralChecker,
)
from tapir.pickup_locations.services.pickup_location_capacity_mode_share_checker import (
    PickupLocationCapacityModeShareChecker,
)
from tapir.pickup_locations.services.pickup_location_delivery_charge_service import (
    PickupLocationDeliveryChargeService,
)
from tapir.pickup_locations.services.pickup_location_highest_usage_after_date_service import (
    PickupLocationHighestUsageAfterDateService,
)
from tapir.pickup_locations.services.pickup_location_deletion_validator import (
    PickupLocationDeletionValidator,
)
from tapir.pickup_locations.services.pickup_location_validator import (
    PickupLocationValidator,
)
from tapir.pickup_locations.services.pickup_locations_with_enough_capacity_provider import (
    PickupLocationsWithEnoughCapacityProvider,
)
from tapir.pickup_locations.services.public_pickup_locations_provider import (
    PublicPickupLocationProvider,
)
from tapir.pickup_locations.services.share_capacities_service import (
    SharesCapacityService,
)
from tapir.subscriptions.serializers import OrderConfirmationResponseSerializer
from tapir.subscriptions.services.contract_start_date_calculator import (
    ContractStartDateCalculator,
)
from tapir.subscriptions.services.order_validator import OrderValidator
from tapir.subscriptions.services.tapir_order_builder import TapirOrderBuilder
from tapir.utils.services.tapir_cache import TapirCache
from tapir.utils.shortcuts import get_monday
from tapir.wirgarten.constants import Permission
from tapir.wirgarten.models import (
    PickupLocation,
    PickupLocationCapability,
    PickupLocationOpeningTime,
    ProductType,
    Member,
    GrowingPeriod,
    LocationRoute,
)
from tapir.wirgarten.parameter_keys import ParameterKeys
from tapir.wirgarten.service.delivery import calculate_pickup_location_change_date
from tapir.wirgarten.service.products import get_active_and_future_subscriptions
from tapir.wirgarten.utils import get_today, check_permission_or_self


class PickupLocationCapacitiesView(APIView):
    @extend_schema(
        responses={200: PickupLocationCapacitiesSerializer()},
        parameters=[OpenApiParameter(name="pickup_location_id", type=str)],
    )
    def get(self, request):
        if not request.user.has_perm(Permission.Products.VIEW):
            return Response(status=status.HTTP_403_FORBIDDEN)

        pickup_location = get_object_or_404(
            PickupLocation, id=request.query_params.get("pickup_location_id")
        )

        data = {
            "pickup_location_id": pickup_location.id,
            "pickup_location_name": pickup_location.name,
            "capacities_by_shares": self.build_serializer_data_picking_mode_shares(
                pickup_location, cache={}
            ),
        }

        return Response(
            PickupLocationCapacitiesSerializer(data).data,
            status=status.HTTP_200_OK,
        )

    @classmethod
    def build_serializer_data_picking_mode_shares(
        cls, pickup_location: PickupLocation, cache: dict
    ):
        capacities = SharesCapacityService.get_available_share_capacities_for_pickup_location_by_product_type(
            pickup_location, cache=cache
        )

        return [
            {
                "product_type_id": product_type.id,
                "product_type_name": product_type.name,
                "capacity": capacity,
            }
            for product_type, capacity in capacities.items()
        ]

    @extend_schema(
        responses={200: str, 400: str},
        request=PickupLocationCapacitiesSerializer(),
    )
    def patch(self, request):
        if not request.user.has_perm(Permission.Products.MANAGE):
            return Response(status=status.HTTP_403_FORBIDDEN)

        request_serializer = PickupLocationCapacitiesSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)

        pickup_location = get_object_or_404(
            PickupLocation, id=request_serializer.validated_data["pickup_location_id"]
        )

        self.save_capacities_by_share(
            pickup_location,
            request_serializer.validated_data["capacities_by_shares"],
        )

        return Response("OK", status=status.HTTP_200_OK)

    @staticmethod
    def save_capacities_by_share(pickup_location: PickupLocation, capacities_by_shares):
        PickupLocationCapability.objects.filter(
            pickup_location=pickup_location
        ).delete()
        PickupLocationCapability.objects.bulk_create(
            [
                PickupLocationCapability(
                    pickup_location=pickup_location,
                    product_type_id=capacity["product_type_id"],
                    max_capacity=capacity.get("capacity", None),
                )
                for capacity in capacities_by_shares
            ]
        )


class PickupLocationAdminViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PickupLocation.objects.prefetch_related("opening_times")
    serializer_class = PickupLocationSerializer
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["cache"] = {}
        return context

    @extend_schema(
        request=PickupLocationSaveRequestSerializer,
        responses={201: PickupLocationSerializer, 400: dict},
    )
    def create(self, request: Request, *args, **kwargs) -> Response:
        data = self._save(request=request, pickup_location=PickupLocation())
        return Response(data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=PickupLocationSaveRequestSerializer,
        responses={200: PickupLocationSerializer, 400: dict},
    )
    def update(self, request: Request, *args, **kwargs) -> Response:
        data = self._save(request=request, pickup_location=self.get_object())
        return Response(data, status=status.HTTP_200_OK)

    def _save(self, request: Request, pickup_location: PickupLocation) -> dict:
        request_serializer = PickupLocationSaveRequestSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)

        opening_times = [
            PickupLocationOpeningTime(pickup_location=pickup_location, **opening_time)
            for opening_time in request_serializer.validated_data.pop("opening_times")
        ]
        for field_name, value in request_serializer.validated_data.items():
            setattr(pickup_location, field_name, value)

        errors = PickupLocationValidator.validate(
            pickup_location=pickup_location, opening_times=opening_times, cache={}
        )
        if errors:
            raise serializers.ValidationError(errors)

        with transaction.atomic():
            pickup_location.save()
            PickupLocationOpeningTime.objects.filter(
                pickup_location=pickup_location
            ).delete()
            PickupLocationOpeningTime.objects.bulk_create(opening_times)

        return self.get_serializer(self.get_queryset().get(id=pickup_location.id)).data

    @extend_schema(responses={204: None, 400: str})
    def destroy(self, request: Request, *args, **kwargs) -> Response:
        pickup_location = self.get_object()
        error = PickupLocationDeletionValidator.validate(
            pickup_location=pickup_location
        )
        if error is not None:
            return Response(error, status=status.HTTP_400_BAD_REQUEST)

        pickup_location.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PickupLocationCapacityEvolutionView(APIView):
    @extend_schema(
        responses={200: PickupLocationCapacityEvolutionSerializer()},
        parameters=[OpenApiParameter(name="pickup_location_id", type=str)],
    )
    def get(self, request):
        if not request.user.has_perm(Permission.Products.VIEW):
            return Response(status=status.HTTP_403_FORBIDDEN)

        pickup_location = get_object_or_404(
            PickupLocation, id=request.query_params.get("pickup_location_id")
        )
        cache = {}
        data = self.build_data_for_picking_mode_shares(pickup_location, cache)

        return Response(PickupLocationCapacityEvolutionSerializer(data).data)

    @staticmethod
    def build_data_for_picking_mode_shares(
        pickup_location: PickupLocation, cache: dict
    ):
        data_points = []
        product_types = ProductType.objects.order_by("order_in_bestellwizard")
        capacities_by_product_type = SharesCapacityService.get_available_share_capacities_for_pickup_location_by_product_type(
            pickup_location, cache=cache
        )

        max_date = PickupLocationHighestUsageAfterDateService.get_date_of_last_possible_capacity_change(
            pickup_location, cache
        )
        current_date = get_today()
        while current_date < max_date:
            values = []
            for product_type in product_types:
                capacity = capacities_by_product_type.get(product_type, 0)
                if capacity is None:
                    values.append("Unbegrenzt")
                else:
                    values.append(
                        locale.format_string(
                            "%.2f",
                            PickupLocationCapacityModeShareChecker.get_free_capacity_at_date(
                                pickup_location=pickup_location,
                                product_type=product_type,
                                reference_date=current_date,
                                cache=cache,
                            ),
                        )
                    )
            if len(data_points) == 0 or data_points[-1]["values"] != values:
                data_points.append(
                    {
                        "date": current_date,
                        "values": values,
                    }
                )

            current_date = get_monday(current_date + datetime.timedelta(days=7))

        return {
            "table_headers": product_types.values_list("name", flat=True),
            "data_points": data_points,
        }


class PickupLocationMemberViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = PublicPickupLocationSerializer

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cache = {}

    def get_queryset(self):
        reference_date = ContractStartDateCalculator.get_next_contract_start_date(
            reference_date=get_today(cache=self.cache),
            apply_buffer_time=False,
            cache=self.cache,
        )
        return PublicPickupLocationProvider.get_pickup_locations_available_for_members(
            cache=self.cache,
            include_hidden_in_bestell_wizard=self.request.user.has_perm(
                Permission.Accounts.MANAGE
            ),
            reference_date=reference_date,
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["cache"] = self.cache
        return context


class PickupLocationCapacityCheckApiView(APIView):
    permission_classes = []

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.cache = {}

    @extend_schema(
        responses={200: PickupLocationCapacityCheckResponseSerializer()},
        request=PickupLocationCapacityCheckRequestSerializer,
    )
    def post(self, request):
        serializer = PickupLocationCapacityCheckRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order = TapirOrderBuilder.build_tapir_order_from_shopping_cart_serializer(
            shopping_cart=serializer.validated_data["shopping_cart"], cache=self.cache
        )

        subscription_start = ContractStartDateCalculator.get_next_contract_start_date(
            reference_date=get_today(cache=self.cache),
            apply_buffer_time=True,
            cache=self.cache,
        )

        pickup_location_ids_with_enough_capacity_for_order = (
            PickupLocationsWithEnoughCapacityProvider.get_pickup_location_ids(
                order=order, subscription_start=subscription_start, cache=self.cache
            )
        )

        return Response(
            PickupLocationCapacityCheckResponseSerializer(
                {
                    "pickup_location_ids_with_enough_capacity_for_order": pickup_location_ids_with_enough_capacity_for_order
                }
            ).data
        )


class GetMemberPickupLocationApiView(APIView):
    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        parameters=[
            OpenApiParameter(name="member_id", type=str),
            OpenApiParameter(name="growing_period_id", type=str, required=False),
        ],
        responses={
            200: inline_serializer(
                name="mpl",
                fields={
                    "has_location": serializers.BooleanField(),
                    "location": PublicPickupLocationSerializer(required=False),
                },
            )
        },
    )
    def get(self, request):
        member_id = request.query_params.get("member_id")
        check_permission_or_self(member_id, request)
        member = get_object_or_404(Member, id=member_id)

        growing_period_id = request.query_params.get("growing_period_id", None)
        if growing_period_id:
            growing_period = get_object_or_404(GrowingPeriod, id=growing_period_id)
            reference_date = ContractStartDateCalculator.get_next_contract_start_date_in_growing_period(
                growing_period=growing_period,
                apply_buffer_time=False,
                cache=self.cache,
            )
        else:
            reference_date = ContractStartDateCalculator.get_next_contract_start_date(
                reference_date=get_today(cache=self.cache),
                apply_buffer_time=False,
                cache=self.cache,
            )

        pickup_location_id = MemberPickupLocationGetter.get_member_pickup_location_id(
            member=member, reference_date=reference_date
        )

        if pickup_location_id is None:
            return Response({"has_location": False})

        pickup_location = TapirCache.get_pickup_location_by_id(
            cache=self.cache, pickup_location_id=pickup_location_id
        )
        return Response(
            {
                "has_location": True,
                "location": PublicPickupLocationSerializer(
                    pickup_location, context={"cache": self.cache}
                ).data,
            }
        )


class ChangeMemberPickupLocationApiView(APIView):
    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(responses={200: MemberPickupLocationChangeDateSerializer})
    def get(self, request):
        valid_from = calculate_pickup_location_change_date(cache=self.cache)

        return Response(
            MemberPickupLocationChangeDateSerializer(
                {
                    "valid_from": valid_from,
                    "takes_effect_immediately": valid_from
                    <= get_today(cache=self.cache),
                    "weekday_limit": get_parameter_value(
                        ParameterKeys.MEMBER_PICKUP_LOCATION_CHANGE_UNTIL,
                        cache=self.cache,
                    ),
                }
            ).data
        )

    @extend_schema(
        request=ChangeMemberPickupLocationRequestSerializer,
        responses={200: OrderConfirmationResponseSerializer},
    )
    def post(self, request):
        serializer = ChangeMemberPickupLocationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member_id = serializer.validated_data["member_id"]
        check_permission_or_self(member_id, request)
        if not request.user.has_perm(
            Permission.Accounts.MANAGE
        ) and not get_parameter_value(
            ParameterKeys.MEMBERS_CAN_CHANGE_PICKUP_LOCATION, cache=self.cache
        ):
            raise PermissionDenied()
        member = get_object_or_404(Member, id=member_id)
        new_pickup_location_id = serializer.validated_data["pickup_location_id"]
        new_pickup_location = get_object_or_404(
            PickupLocation, id=new_pickup_location_id
        )

        delivery_address = serializer.validated_data.get("delivery_address")
        if delivery_address is not None and new_pickup_location.is_home_delivery:
            MemberDeliveryAddressSetter.apply_delivery_address_input(
                target=member,
                delivery_address_input=DeliveryAddressInput(**delivery_address),
            )

        valid_from = calculate_pickup_location_change_date(cache=self.cache)

        try:
            self.validate(
                member=member,
                new_pickup_location=new_pickup_location,
                valid_from=valid_from,
                actor_can_manage_accounts=request.user.has_perm(
                    Permission.Accounts.MANAGE
                ),
            )
        except ValidationError as error:
            return Response(
                OrderConfirmationResponseSerializer(
                    {"order_confirmed": False, "error": error.message}
                ).data
            )

        with transaction.atomic():
            MemberDeliveryAddressSetter.save_delivery_address(
                member=member, actor=request.user
            )
            MemberPickupLocationSetter.link_member_to_pickup_location(
                pickup_location_id=new_pickup_location_id,
                member=member,
                valid_from=valid_from,
                actor=request.user,
                cache=self.cache,
            )

        return Response(
            OrderConfirmationResponseSerializer(
                {"order_confirmed": True, "error": None}
            ).data
        )

    def validate(
        self,
        member: Member,
        new_pickup_location: PickupLocation,
        valid_from: datetime.date,
        actor_can_manage_accounts: bool,
    ):
        old_pickup_location_id = (
            MemberPickupLocationGetter.get_member_pickup_location_id(
                member=member, reference_date=valid_from
            )
        )
        if old_pickup_location_id == new_pickup_location.id:
            raise ValidationError(
                "Das Mitglied ist dort eingetragen."
                if actor_can_manage_accounts
                else "Du bist dort eingetragen."
            )

        if new_pickup_location.id == get_parameter_value(
            key=ParameterKeys.DELIVERY_DONATION_FORWARD_TO_PICKUP_LOCATION,
            cache=self.cache,
        ):
            raise ValidationError(
                "Dieser Abholort kann nicht ausgewählt werden (das ist der Sonder-Abholort für Spenden)."
            )

        if (
            new_pickup_location.hidden_in_bestell_wizard
            and not actor_can_manage_accounts
        ):
            raise ValidationError(
                "Dieser Abholort kann nur von der Verwaltung zugewiesen werden."
            )

        if not PickupLocationActiveFilter.get_active_at_date(
            PickupLocation.objects.filter(id=new_pickup_location.id), valid_from
        ).exists():
            raise ValidationError(
                "Dieser Abholort ist für den gewählten Zeitpunkt nicht verfügbar."
            )

        subscriptions = (
            get_active_and_future_subscriptions(cache=self.cache)
            .filter(member=member)
            .select_related("product")
        )
        order = {
            subscription.product: subscription.quantity
            for subscription in subscriptions
        }
        if not OrderValidator.does_order_need_a_pickup_location(
            order=order, cache=self.cache
        ):
            raise ValidationError("Für diese Verträge ist keine Abholung nötig.")

        change_date = (
            calculate_pickup_location_change_date(cache=self.cache)
            if old_pickup_location_id is not None
            else get_today(cache=self.cache)
        )

        if not PickupLocationCapacityGeneralChecker.does_pickup_location_have_enough_capacity_to_add_subscriptions(
            pickup_location=new_pickup_location,
            order=order,
            already_registered_member=member,
            subscription_start=change_date,
            cache=self.cache,
        ):
            raise ValidationError(
                "Dieser Abholort hat nicht genug Kapazitäten für die Verträge des Mitglieds."
                if actor_can_manage_accounts
                else "Dieser Abholort hat nicht genug Kapazitäten für deine Verträge."
            )

        HomeDeliveryAddressValidator.validate(
            address_owner=member, pickup_location=new_pickup_location
        )


class PickupLocationDeliveryChargesView(APIView):
    @extend_schema(
        responses={200: PickupLocationDeliveryChargesResponseSerializer()},
        parameters=[OpenApiParameter(name="pickup_location_id", type=str)],
    )
    def get(self, request):
        if not request.user.has_perm(Permission.Products.VIEW):
            return Response(status=status.HTTP_403_FORBIDDEN)

        pickup_location = get_object_or_404(
            PickupLocation, id=request.query_params.get("pickup_location_id")
        )
        entries = PickupLocationDeliveryCharge.objects.filter(
            pickup_location=pickup_location
        ).order_by("-valid_from")

        return Response(
            PickupLocationDeliveryChargesResponseSerializer(
                {
                    "pickup_location_id": pickup_location.id,
                    "pickup_location_name": pickup_location.name,
                    "entries": entries,
                }
            ).data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        responses={200: str, 400: str},
        request=PickupLocationDeliveryChargeCreateRequestSerializer(),
    )
    def post(self, request):
        if not request.user.has_perm(Permission.Products.MANAGE):
            return Response(status=status.HTTP_403_FORBIDDEN)

        request_serializer = PickupLocationDeliveryChargeCreateRequestSerializer(
            data=request.data
        )
        request_serializer.is_valid(raise_exception=True)

        pickup_location = get_object_or_404(
            PickupLocation,
            id=request_serializer.validated_data["pickup_location_id"],
        )

        try:
            PickupLocationDeliveryChargeService.save_charge(
                pickup_location=pickup_location,
                amount=request_serializer.validated_data["amount"],
                valid_from=request_serializer.validated_data["valid_from"],
                cache={},
            )
        except ValidationError as error:
            return Response(
                {"error": error.message}, status=status.HTTP_400_BAD_REQUEST
            )

        return Response("OK", status=status.HTTP_200_OK)

    @extend_schema(
        responses={200: str, 400: str},
        parameters=[OpenApiParameter(name="id", type=str)],
    )
    def delete(self, request):
        if not request.user.has_perm(Permission.Products.MANAGE):
            return Response(status=status.HTTP_403_FORBIDDEN)

        charge_id = request.query_params.get("id")

        try:
            PickupLocationDeliveryChargeService.delete_charge(
                charge_id=charge_id, cache={}
            )
        except PickupLocationDeliveryCharge.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        except ValidationError as error:
            return Response(
                {"error": error.message}, status=status.HTTP_400_BAD_REQUEST
            )

        return Response("OK", status=status.HTTP_200_OK)


class LocationRouteViewSet(viewsets.ModelViewSet):
    queryset = LocationRoute.objects.order_by("name")
    serializer_class = LocationRouteSerializer
    permission_classes = [permissions.IsAuthenticated, HasCoopManagePermission]


class MemberDeliveryAddressApiView(APIView):
    def __init__(self):
        super().__init__()
        self.cache = {}

    @extend_schema(
        parameters=[OpenApiParameter(name="member_id", type=str)],
        responses={200: MemberDeliveryAddressSerializer},
    )
    def get(self, request):
        member = self.get_member_and_check_permission(request=request)

        return Response(
            MemberDeliveryAddressSerializer(
                {
                    "same_as_billing_address": member.delivery_same_as_billing_address,
                    "street": member.delivery_street,
                    "street_2": member.delivery_street_2,
                    "postcode": member.delivery_postcode,
                    "city": member.delivery_city,
                    "country": str(member.delivery_country),
                    "drop_off_location": member.delivery_drop_off_location,
                    "change_warning_text": self.get_change_warning_text(),
                }
            ).data
        )

    @extend_schema(
        parameters=[OpenApiParameter(name="member_id", type=str)],
        request=DeliveryAddressSerializer,
        responses={200: OrderConfirmationResponseSerializer},
    )
    def put(self, request):
        member = self.get_member_and_check_permission(request=request)
        serializer = DeliveryAddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        MemberDeliveryAddressSetter.apply_delivery_address_input(
            target=member,
            delivery_address_input=DeliveryAddressInput(**serializer.validated_data),
        )

        try:
            for (
                pickup_location
            ) in MemberPickupLocationGetter.get_current_and_future_home_delivery_locations(
                member_id=member.id,
                reference_date=get_today(cache=self.cache),
                cache=self.cache,
            ):
                HomeDeliveryAddressValidator.validate(
                    address_owner=member, pickup_location=pickup_location
                )
        except ValidationError as error:
            return Response(
                OrderConfirmationResponseSerializer(
                    {"order_confirmed": False, "error": error.message}
                ).data
            )

        MemberDeliveryAddressSetter.save_delivery_address(
            member=member, actor=request.user
        )

        return Response(
            OrderConfirmationResponseSerializer(
                {"order_confirmed": True, "error": None}
            ).data
        )

    @staticmethod
    def get_member_and_check_permission(request: Request) -> Member:
        member_id = request.query_params.get("member_id")
        check_permission_or_self(member_id, request)
        return get_object_or_404(Member, id=member_id)

    def get_change_warning_text(self) -> str:
        if calculate_pickup_location_change_date(cache=self.cache) <= get_today(
            cache=self.cache
        ):
            return ""

        return get_parameter_value(
            key=ParameterKeys.MEMBER_DELIVERY_ADDRESS_CHANGE_WARNING_TEXT,
            cache=self.cache,
        )
