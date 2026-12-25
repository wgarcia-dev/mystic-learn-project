from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from apps.commerce.billing.models import Invoice
from apps.commerce.billing.services import process_invoice_delivery
from apps.commerce.payments.models import Payment


class Command(BaseCommand):
    help = (
        "Reintenta comprobantes ausentes, pendientes o fallidos de pagos completados."
    )

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        limit = options["limit"]

        if limit <= 0:
            raise CommandError("--limit must be positive")

        payment_ids = list(
            Payment.objects.filter(status=Payment.Status.COMPLETED)
            .filter(
                Q(invoice__isnull=True)
                | Q(
                    invoice__generation_status__in=[
                        Invoice.GenerationStatus.PENDING,
                        Invoice.GenerationStatus.FAILED,
                    ]
                )
                | Q(
                    invoice__delivery_status__in=[
                        Invoice.DeliveryStatus.PENDING,
                        Invoice.DeliveryStatus.FAILED,
                    ]
                )
            )
            .order_by("pk")
            .values_list("pk", flat=True)[:limit]
        )

        completed = 0

        for payment_id in payment_ids:
            invoice = process_invoice_delivery(payment_id)

            if invoice and invoice.delivery_status == Invoice.DeliveryStatus.SENT:
                completed += 1

        self.stdout.write(
            f"Retried {len(payment_ids)} invoice delivery(s); completed {completed}."
        )
