from django.urls import path

from apps.commerce.billing.views import (
    InvoiceDetailView,
    InvoiceDownloadView,
    InvoiceListView,
)

app_name = "billing"

urlpatterns = [
    path("", InvoiceListView.as_view(), name="invoice_list"),
    path("<str:number>/", InvoiceDetailView.as_view(), name="invoice_detail"),
    path(
        "<str:number>/download/", InvoiceDownloadView.as_view(), name="invoice_download"
    ),
]
