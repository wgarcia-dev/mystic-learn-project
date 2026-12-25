import uuid

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.learning.analytics.models import LearningEvent, LearningSession


class Command(BaseCommand):
    help = "Cierra sesiones de aprendizaje abandonadas inactivas durante un período determinado."

    def add_arguments(self, parser):
        parser.add_argument(
            "--minutes",
            type=int,
            default=30,
            help="Número de minutos de inactividad para considerar una sesión como abandonada (default: 30).",
        )

    def handle(self, *args, **options):
        minutes = options["minutes"]
        if minutes <= 0:
            raise CommandError("--minutes debe ser un entero mayor que cero.")
        cutoff = timezone.now() - timezone.timedelta(minutes=minutes)

        # Filtrar sesiones completadas (sin ended_at) que han tenido
        # última actividad hace más de 'minutes' minutos
        stale_sessions = LearningSession.objects.filter(
            ended_at__isnull=True,
            completed_at__isnull=True,
            last_activity_at__lt=cutoff,
        ).order_by("last_activity_at")

        closed_count = 0
        event_created_count = 0

        # Procesar por lotes de 500 para evitar problemas de memoria
        for session in stale_sessions.iterator(chunk_size=500):
            with transaction.atomic():
                locked_session = (
                    LearningSession.objects.select_for_update()
                    .filter(
                        pk=session.pk,
                        ended_at__isnull=True,
                        completed_at__isnull=True,
                        last_activity_at__lt=cutoff,
                    )
                    .first()
                )
                if locked_session is None:
                    continue
                locked_session.ended_at = timezone.now()
                locked_session.save(update_fields=["ended_at"])
                event_id = uuid.uuid5(locked_session.token, "abandon")
                _, event_created = LearningEvent.objects.get_or_create(
                    session=locked_session,
                    event_id=event_id,
                    defaults={
                        "kind": "abandon",
                        "metadata": {
                            "closed_by_command": True,
                            "stale_minutes": minutes,
                        },
                    },
                )

            if event_created:
                event_created_count += 1

            closed_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Cerradas {closed_count} sesiones abandonadas, {event_created_count} eventos creados."
            )
        )
