from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.generic import DetailView, ListView, View
from django.views.generic.base import TemplateView

from apps.common.custom_auth.permissions import StudentRequiredMixin
from apps.learning.certificates import services
from apps.learning.certificates.models import Certificate


class CertificateListView(LoginRequiredMixin, StudentRequiredMixin, ListView):
    """Sala de trofeos: todos los certificados del jugador logueado."""

    model = Certificate
    template_name = "certificates/certificate_list.html"
    context_object_name = "certificates"
    paginate_by = 20

    def get_queryset(self):
        return self.request.user.certificates.select_related("course", "course__owner")


class CertificateDetailView(LoginRequiredMixin, StudentRequiredMixin, DetailView):
    """Tarjeta holográfica coleccionable del certificado con su QR único."""

    model = Certificate
    template_name = "certificates/certificate_detail.html"
    context_object_name = "certificate"

    def get_queryset(self):
        return Certificate.objects.filter(user=self.request.user)

    def get_object(self, queryset=None):
        return get_object_or_404(
            self.get_queryset(),
            code=self.kwargs.get("code"),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        certificate = self.object
        verify_url = services.build_verification_url(certificate)
        context["verify_url"] = verify_url
        context["qr_data"] = services.qr_data_uri(verify_url)
        return context


class CertificateDownloadView(LoginRequiredMixin, StudentRequiredMixin, DetailView):
    """Descarga el PDF ya generado con reportlab (tarjeta coleccionable)."""

    model = Certificate

    def get_queryset(self):
        return Certificate.objects.filter(user=self.request.user)

    def get_object(self, queryset=None):
        return get_object_or_404(
            self.get_queryset(),
            code=self.kwargs.get("code"),
        )

    def get(self, request, *args, **kwargs):
        certificate = self.get_object()

        if not certificate.pdf or not certificate.pdf.storage.exists(
            certificate.pdf.name
        ):
            raise Http404("Certificado no disponible")
        pdf = certificate.pdf.storage.open(certificate.pdf.name, "rb")
        filename = f"certificado-{certificate.code}.pdf"
        return FileResponse(
            pdf, as_attachment=True, filename=filename, content_type="application/pdf"
        )


class CertificateVerifyView(TemplateView):
    """Página pública que valida un certificado por su código QR único."""

    template_name = "certificates/certificate_verify.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        code = kwargs.get("code", "")
        certificate = (
            Certificate.objects.select_related("user", "course")
            .filter(code=code)
            .first()
        )
        context["certificate"] = certificate
        context["valid"] = certificate is not None
        return context
