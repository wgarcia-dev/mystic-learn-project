from django.core.management.base import BaseCommand

from apps.education.notifications.email_services import (
    retryable_delivery_ids,
    send_outbound_email,
)


class Command(BaseCommand):
    help = "Retry failed outbound email deliveries."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        limit = max(options["limit"], 0)
        delivery_ids = retryable_delivery_ids(limit=limit)
        sent_count = sum(
            send_outbound_email(delivery_id) for delivery_id in delivery_ids
        )
        failed_count = len(delivery_ids) - sent_count
        self.stdout.write(
            self.style.SUCCESS(
                f"Retried {len(delivery_ids)} delivery(s); sent {sent_count}, failed {failed_count}."
            )
        )
