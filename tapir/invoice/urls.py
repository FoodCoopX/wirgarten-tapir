from django.urls import path

from tapir.invoice import views

app_name = "invoice"

urlpatterns = [
    path("", views.InvoiceListView.as_view(), name="invoice_list"),
    path(
        "admin/",
        views.InvoiceAdminListView.as_view(preset="invoices"),
        name="invoice_admin_list",
    ),
    path(
        "admin/credit_notes/",
        views.InvoiceAdminListView.as_view(preset="credit_notes"),
        name="invoice_credit_note_admin_list",
    ),
    path(
        "admin/api/list",
        views.InvoiceAdminListApiView.as_view(preset="invoices"),
        name="invoice_admin_list_api",
    ),
    path(
        "admin/credit_notes/api/list",
        views.InvoiceAdminListApiView.as_view(preset="credit_notes"),
        name="invoice_credit_note_admin_list_api",
    ),
    path(
        "admin/api/config",
        views.InvoiceAdminListConfigApiView.as_view(preset="invoices"),
        name="invoice_admin_list_config_api",
    ),
    path(
        "admin/credit_notes/api/config",
        views.InvoiceAdminListConfigApiView.as_view(preset="credit_notes"),
        name="invoice_credit_note_admin_list_config_api",
    ),
    path(
        "admin/month.zip",
        views.InvoiceMonthZipView.as_view(),
        name="invoice_month_zip",
    ),
    path(
        "admin/export.csv",
        views.InvoiceCsvExportView.as_view(),
        name="invoice_export_csv",
    ),
    path(
        "admin/reconciliation/",
        views.InvoiceReconciliationView.as_view(),
        name="invoice_reconciliation",
    ),
    path(
        "t/<str:token>",
        views.InvoiceTokenDownloadView.as_view(),
        name="invoice_token_download",
    ),
    path(
        "<str:invoice_id>/file",
        views.InvoiceDownloadView.as_view(),
        name="invoice_download",
    ),
    path(
        "<str:invoice_id>/preview",
        views.InvoicePreviewView.as_view(),
        name="invoice_preview",
    ),
    path(
        "preview/<str:member_id>/<str:purpose>/<str:period_start>",
        views.InvoicePotentialPreviewView.as_view(),
        name="invoice_potential_preview",
    ),
    path(
        "<str:invoice_id>/recreate",
        views.InvoiceRecreateView.as_view(),
        name="invoice_recreate",
    ),
    path(
        "<str:invoice_id>/reissue",
        views.InvoiceReissueView.as_view(),
        name="invoice_reissue",
    ),
    path(
        "<str:invoice_id>/send",
        views.InvoiceSendView.as_view(),
        name="invoice_send",
    ),
    path(
        "<str:invoice_id>/cancel",
        views.InvoiceCancelView.as_view(),
        name="invoice_cancel",
    ),
    path("<str:invoice_id>", views.InvoiceDeleteView.as_view(), name="invoice_delete"),
    path("api/list", views.InvoiceListApiView.as_view(), name="invoice_api_list"),
]
