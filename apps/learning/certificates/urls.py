from django.urls import path

from apps.learning.certificates.views import (
    CertificateDetailView,
    CertificateDownloadView,
    CertificateListView,
    CertificateVerifyView,
)

app_name = "certificates"

urlpatterns = [
    path("hall/", CertificateListView.as_view(), name="certificate_list"),
    path(
        "certificate/<str:code>/",
        CertificateDetailView.as_view(),
        name="certificate_detail",
    ),
    path(
        "certificate/<str:code>/download/",
        CertificateDownloadView.as_view(),
        name="certificate_download",
    ),
    path(
        "verify/<str:code>/", CertificateVerifyView.as_view(), name="certificate_verify"
    ),
]
