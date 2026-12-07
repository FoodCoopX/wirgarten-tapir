from django.urls import path
from rest_framework.routers import DefaultRouter

from tapir.pickup_locations import views

app_name = "pickup_locations"
urlpatterns = [
    path(
        "api/pickup_location_capacities",
        views.PickupLocationCapacitiesView.as_view(),
        name="pickup_location_capacities",
    ),
    path(
        "api/pickup_location_delivery_charges",
        views.PickupLocationDeliveryChargesView.as_view(),
        name="pickup_location_delivery_charges",
    ),
    path(
        "api/pickup_location_capacity_evolution",
        views.PickupLocationCapacityEvolutionView.as_view(),
        name="pickup_location_capacity_evolution",
    ),
    path(
        "api/pickup_location_capacity_check",
        views.PickupLocationCapacityCheckApiView.as_view(),
        name="pickup_location_capacity_check",
    ),
    path(
        "api/get_member_pickup_location",
        views.GetMemberPickupLocationApiView.as_view(),
        name="get_member_pickup_location",
    ),
    path(
        "api/change_member_pickup_location",
        views.ChangeMemberPickupLocationApiView.as_view(),
        name="change_member_pickup_location",
    ),
    path(
        "api/member_delivery_address",
        views.MemberDeliveryAddressApiView.as_view(),
        name="member_delivery_address",
    ),
]

router = DefaultRouter()
router.register(
    r"admin_pickup_locations",
    views.PickupLocationAdminViewSet,
    basename="admin_pickup_locations",
)
router.register(
    r"member_pickup_locations",
    views.PickupLocationMemberViewSet,
    basename="member_pickup_locations",
)
router.register(
    r"location_routes",
    views.LocationRouteViewSet,
    basename="location_routes",
)
urlpatterns += router.urls
