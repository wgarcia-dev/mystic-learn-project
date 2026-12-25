from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from apps.learning.certificates.models import Certificate
from apps.learning.certificates.services import (
    ensure_certificate_pdf,
    queue_certificate_email,
)


class Command(BaseCommand):
    help = "Genera PDFs nunca emitidos y encola su entrega de certificado."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        limit = options["limit"]
        if limit <= 0:
            raise CommandError("--limit must be positive")
        certificate_ids = list(
            Certificate.objects.filter(
                Q(pdf="") | Q(pdf__isnull=True),
                pdf_generation_status__in=[
                    Certificate.PdfGenerationStatus.PENDING,
                    Certificate.PdfGenerationStatus.FAILED,
                ],
                user__isnull=False,
            )
            .exclude(user__email="")
            .order_by("pk")
            .values_list("pk", flat=True)[:limit]
        )
        delivered = 0
        for certificate_id in certificate_ids:
            certificate = Certificate.objects.get(pk=certificate_id)
            try:
                ensure_certificate_pdf(certificate)
            except Exception:
                continue
            delivery = queue_certificate_email(certificate_id)
            if delivery:
                delivery.refresh_from_db()
                if delivery.status == delivery.Status.SENT:
                    delivered += 1
        self.stdout.write(
            f"Retried {len(certificate_ids)} certificate delivery(s); sent {delivered}."
        )
