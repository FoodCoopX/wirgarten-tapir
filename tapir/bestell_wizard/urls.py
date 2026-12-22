from django.urls import path

from tapir.bestell_wizard import views

app_name = "bestell_wizard"
urlpatterns = [
    path(
        "api/order_evaluation",
        views.BestellWizardOrderEvaluationApiView.as_view(),
        name="order_evaluation",
    ),
    path(
        "api/bestell_wizard_base_data",
        views.BestellWizardBaseDataApiView.as_view(),
        name="bestell_wizard_base_data",
    ),
    path(
        "bestell_wizard_mobile",
        views.BestellWizardMobileView.as_view(),
        name="bestell_wizard_mobile",
    ),
    path(
        "bestell_wizard_coop_shares/<str:member_id>",
        views.BestellWizardCoopSharesView.as_view(),
        name="bestell_wizard_coop_shares",
    ),
    path(
        "bestell_wizard_association_membership/<str:member_id>",
        views.BestellWizardAssociationMembershipView.as_view(),
        name="bestell_wizard_association_membership",
    ),
    path(
        "bestell_wizard_product_type/<str:member_id>/<str:product_type_id>",
        views.BestellWizardProductTypeView.as_view(),
        name="bestell_wizard_product_type",
    ),
    path(
        "bestell_wizard_confirm_order",
        views.BestellWizardConfirmOrderApiView.as_view(),
        name="bestell_wizard_confirm_order",
    ),
    path(
        "api/is_email_address_valid",
        views.PublicBestellWizardIsEmailAddressValidApiView.as_view(),
        name="is_email_address_valid",
    ),
    path(
        "api/order_feedbacks",
        views.OrderFeedbackListApiView.as_view(),
        name="order_feedbacks",
    ),
]
