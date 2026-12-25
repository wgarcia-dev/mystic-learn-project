from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.views.generic import DetailView, ListView, View

from apps.commerce.billing.models import Invoice


class InvoiceAccessMixin(LoginRequiredMixin):
    def get_queryset(self):
        queryset = Invoice.objects.select_related("purchaser", "course")

        if self.request.user.is_admin_user:
            return queryset

        return queryset.filter(purchaser=self.request.user)


class InvoiceListView(InvoiceAccessMixin, ListView):
    model = Invoice
    template_name = "billing/invoice_list.html"
    context_object_name = "invoices"
    paginate_by = 20


class InvoiceDetailView(InvoiceAccessMixin, DetailView):
    model = Invoice
    template_name = "billing/invoice_detail.html"
    context_object_name = "invoice"

    def get_object(self, queryset=None):
        return get_object_or_404(
            self.get_queryset(),
            number=self.kwargs.get("number"),
        )


class InvoiceDownloadView(InvoiceAccessMixin, View):
    def get(self, request, *args, **kwargs):
        invoice = self.get_queryset().filter(number=kwargs["number"]).first()

        if (
            not invoice
            or not invoice.pdf
            or not invoice.pdf.storage.exists(invoice.pdf.name)
        ):
            raise Http404("Comprobante no disponible")

        document = invoice.pdf.storage.open(invoice.pdf.name, "rb")

        return FileResponse(
            document,
            as_attachment=True,
            filename=f"comprobante-{invoice.number}.pdf",
            content_type="application/pdf",
        )
