from django.urls import path
from django.views.generic import RedirectView
from rest_framework.routers import DefaultRouter

from tapir.payments import views

app_name = "payments"
urlpatterns = [
    path(
        "api/member_future_payments",
        views.GetFutureMemberPaymentsApiView.as_view(),
        name="member_future_payments",
    ),
    path(
        "api/member_past_payments",
        views.GetPastMemberPaymentsApiView.as_view(),
        name="member_past_payments",
    ),
    path(
        "api/member_payment_rhythm_data",
        views.GetMemberPaymentRhythmDataApiView.as_view(),
        name="member_payment_rhythm_data",
    ),
    path(
        "api/set_member_payment_rhythm",
        views.SetMemberPaymentRhythmApiView.as_view(),
        name="set_member_payment_rhythm",
    ),
    path(
        "credit_list",
        RedirectView.as_view(pattern_name="payments:payment_list", permanent=True),
        name="credit_list",
    ),
    path(
        "api/member_credit_create",
        views.MemberCreditCreateApiView.as_view(),
        name="member_credit_create",
    ),
    path(
        "api/member_credit_mark_paid",
        views.MemberCreditMarkPaidApiView.as_view(),
        name="member_credit_mark_paid",
    ),
    path(
        "api/member_credit_update",
        views.MemberCreditUpdateApiView.as_view(),
        name="member_credit_update",
    ),
    path(
        "api/member_credit_delete",
        views.MemberCreditDeleteApiView.as_view(),
        name="member_credit_delete",
    ),
    path(
        "api/can_logged_in_user_change_targets_payment_rhythm",
        views.CabLoggedInUserChangeTargetsPaymentRhythm.as_view(),
        name="can_logged_in_user_change_targets_payment_rhythm",
    ),
    path(
        "api/mandate_reference_preview",
        views.MandateReferencePreviewApiView.as_view(),
        name="mandate_reference_preview",
    ),
    path(
        "api/intended_use_preview_contracts",
        views.PaymentIntendedUsePreviewContractsApiView.as_view(),
        name="intended_use_preview_contracts",
    ),
    path(
        "api/intended_use_preview_joker",
        views.CreditIntendedUsePreviewJokerApiView.as_view(),
        name="intended_use_preview_joker",
    ),
    path(
        "api/intended_use_preview_coop_shares",
        views.PaymentIntendedUsePreviewCoopSharesApiView.as_view(),
        name="intended_use_preview_coop_shares",
    ),
    path(
        "payment_transaction_list",
        views.PaymentTransactionsListView.as_view(),
        name="payment_transaction_list",
    ),
    path(
        "payment_list",
        views.PaymentListView.as_view(),
        name="payment_list",
    ),
    path(
        "api/payment_transaction_details",
        views.PaymentTransactionDetailsView.as_view(),
        name="payment_transaction_details",
    ),
    path(
        "api/rebuild_subscription_payments",
        views.RebuildSubscriptionPaymentsApiView.as_view(),
        name="rebuild_subscription_payments",
    ),
    path(
        "api/members_needing_banking_data",
        views.MembersNeedingBankingDataApiView.as_view(),
        name="members_needing_banking_data",
    ),
    path(
        "api/members_needing_banking_data_for_rebuild",
        views.MembersNeedingBankingDataForRebuildApiView.as_view(),
        name="members_needing_banking_data_for_rebuild",
    ),
    path(
        "api/payment_export_exclusion_periods",
        views.PaymentExportExclusionPeriodApiView.as_view(),
        name="payment_export_exclusion_periods",
    ),
    path(
        "api/payment_export_exclusion_periods_overview",
        views.PaymentExportExclusionPeriodOverviewApiView.as_view(),
        name="payment_export_exclusion_periods_overview",
    ),
]

router = DefaultRouter()
router.register(
    r"payment_transactions",
    views.PaymentTransactionViewSet,
    basename="payment_transactions",
)
urlpatterns += router.urls
