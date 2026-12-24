from django.urls import path
from rest_framework.routers import DefaultRouter

from tapir.bakery.views import (
    AvailableBreadsForDeliveryListView,
    CopyWeekSettingsView,
    DeliveryDaysView,
    DirectOrderLimitsView,
    PickupListView,
    PickupLocationsByDeliveryDayView,
    PreferenceSatisfactionMetricsView,
    PreferredBreadStatisticsView,
    SolverApplyView,
    SolverPreviewDetailView,
    SolverPreviewView,
    SolverSettingsView,
)
from tapir.bakery.views_pdfs import (
    baking_list_pdf,
    distribution_list_pdf,
    pickup_list_pdf,
    pickup_lists_all_pdf,
)
from tapir.bakery.views_pictures import bread_picture
from tapir.bakery.views_templates import (
    ChooseBreadsView,
    IngredientsLabelsBreadsView,
    ReportsView,
    WeeklyPlanBreadsView,
)
from tapir.bakery.viewsets import (
    BreadContentViewSet,
    BreadDeliveryViewSet,
    BreadGroupViewSet,
    BreadLabelViewSet,
    BreadSpecificsPerDeliveryDayViewSet,
    BreadsPerPickupLocationPerWeekViewSet,
    BreadsToBakePerWeekViewSet,
    BreadViewSet,
    IngredientViewSet,
    PreferredBreadViewSet,
    StoveSessionViewSet,
)

app_name = "bakery"

urlpatterns = [
    path(
        "available-breads-for-delivery/",
        AvailableBreadsForDeliveryListView.as_view(),
        name="breads-for-delivery-list",
    ),
    path("pickup-list/", PickupListView.as_view(), name="pickup-list"),
    path(
        "ingredients-labels-breads/",
        IngredientsLabelsBreadsView.as_view(),
        name="ingredients-labels-breads",
    ),
    path(
        "weekly-plan-breads/",
        WeeklyPlanBreadsView.as_view(),
        name="weekly-plan-breads",
    ),
    path("choose-breads/", ChooseBreadsView.as_view(), name="choose-breads"),
    path("reports/", ReportsView.as_view(), name="reports"),
    path("breads/<str:bread_id>/picture/", bread_picture, name="bread-picture"),
    path(
        "api/bakery/solver/preview/", SolverPreviewView.as_view(), name="solver-preview"
    ),
    path(
        "api/bakery/solver/preview/detail/",
        SolverPreviewDetailView.as_view(),
        name="solver-preview-detail",
    ),
    path("api/bakery/solver/apply/", SolverApplyView.as_view(), name="solver-apply"),
    path(
        "api/bakery/solver/settings/",
        SolverSettingsView.as_view(),
        name="solver-settings",
    ),
    path(
        "metrics/satisfaction/",
        PreferenceSatisfactionMetricsView.as_view(),
        name="metrics-preference-satisfaction",
    ),
    path(
        "pdf/baking-list/<int:year>/<int:week>/<int:day>/",
        baking_list_pdf,
        name="baking_list_pdf",
    ),
    path(
        "pdf/distribution-list/<int:year>/<int:week>/<int:day>/",
        distribution_list_pdf,
        name="distribution_list_pdf",
    ),
    path(
        "pdf/pickup-list/<int:year>/<int:week>/<int:day>/<str:pickup_location_id>/",
        pickup_list_pdf,
        name="pickup_list_pdf",
    ),
    path(
        "pdf/pickup-lists-all/<int:year>/<int:week>/<int:day>/",
        pickup_lists_all_pdf,
        name="pdf_pickup_lists_all",
    ),
    path(
        "api/preferred-bread-statistics/",
        PreferredBreadStatisticsView.as_view(),
        name="preferred-bread-statistics",
    ),
    path(
        "api/direct-order-limits/",
        DirectOrderLimitsView.as_view(),
        name="direct-order-limits",
    ),
    path(
        "api/copy-week-settings/",
        CopyWeekSettingsView.as_view(),
        name="copy-week-settings",
    ),
    path("api/delivery-days/", DeliveryDaysView.as_view(), name="delivery-days"),
    path(
        "api/pickup-locations-by-delivery-day/",
        PickupLocationsByDeliveryDayView.as_view(),
        name="pickup-locations-by-delivery-day",
    ),
]

router = DefaultRouter()
router.register(
    r"breads-list",
    BreadViewSet,
    basename="breads-list",
)
router.register(
    r"labels",
    BreadLabelViewSet,
    basename="labels",
)
router.register(
    r"bread-groups",
    BreadGroupViewSet,
    basename="bread-groups",
)
router.register(
    r"ingredients",
    IngredientViewSet,
    basename="ingredients",
)
router.register(
    r"breadcontents",
    BreadContentViewSet,
    basename="breadcontents",
)

router.register(r"preferred-breads", PreferredBreadViewSet, basename="preferred-breads")
router.register(
    r"bread-deliveries",
    BreadDeliveryViewSet,
    basename="bread-deliveries",
)
router.register(
    r"stove-sessions",
    StoveSessionViewSet,
    basename="stove-sessions",
)
router.register(
    r"breads-per-pickup-location-per-week",
    BreadsPerPickupLocationPerWeekViewSet,
    basename="breads-per-pickup-location-per-week",
)
router.register(
    r"breads-to-bake-per-week",
    BreadsToBakePerWeekViewSet,
    basename="breads-to-bake-per-week",
)
router.register(
    r"bread-specifics", BreadSpecificsPerDeliveryDayViewSet, basename="bread-specifics"
)


urlpatterns += router.urls
