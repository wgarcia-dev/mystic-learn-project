from django.core.exceptions import PermissionDenied
from django.db import transaction

from apps.education.notifications.services import notify
from apps.learning.certificates.services import issue_certificate
from apps.learning.progress.models.achievement import Achievement
from apps.learning.progress.models.progress import CourseProgress
from apps.learning.progress.models.progress_tracking import CompletedLesson


def get_or_create_progress(user, course):
    return CourseProgress.objects.get_or_create(user=user, course=course)[0]


def complete_lesson(user, lesson):
    with transaction.atomic():
        if not lesson.module.course.is_active:
            raise PermissionDenied("El curso está temporalmente en mantenimiento.")
        if not lesson_quizzes_passed(user, lesson):
            raise PermissionDenied("Debes aprobar todos los retos de la leccion.")
        _completed, created = CompletedLesson.objects.get_or_create(
            user=user, lesson=lesson, defaults={"awarded_xp": lesson.experience_points}
        )
        progress = get_or_create_progress(user, lesson.module.course)
        if created:
            progress.update_percentage()
            certificate = None
            certificate_created = False
            if progress.percentage >= 100.0:
                certificate, certificate_created = issue_certificate(
                    user, lesson.module.course
                )
            if certificate and certificate_created:
                notify(
                    user,
                    f"Curso completado: {lesson.module.course.title}",
                    "Has desbloqueado tu certificado.",
                    link=certificate.get_absolute_url(),
                    kind="achievement",
                )
        grant_module_achievement(user, lesson.module)
        from apps.learning.analytics.services import complete_active_learning_sessions

        complete_active_learning_sessions(user=user, lesson=lesson)
    return progress


def lesson_quizzes_passed(user, lesson):
    from apps.education.courses.models import QuizAttempt

    quiz_ids = set(
        lesson.blocks.filter(content_type__model="quiz").values_list("pk", flat=True)
    )
    if not quiz_ids:
        return True
    passed_ids = set(
        QuizAttempt.objects.filter(
            user=user,
            block_id__in=quiz_ids,
            passed=True,
        ).values_list("block_id", flat=True)
    )
    return quiz_ids <= passed_ids


def complete_content(user, content):
    """Compatibilidad para URLs históricas identificadas por bloque."""
    return complete_lesson(user, content.lesson)


def grant_module_achievement(user, module):
    total = (
        module.lessons.filter(is_published=True, blocks__isnull=False)
        .distinct()
        .count()
    )
    if not total:
        return
    completed = (
        CompletedLesson.objects.filter(
            user=user,
            lesson__module=module,
            lesson__is_published=True,
            lesson__blocks__isnull=False,
        )
        .distinct()
        .count()
    )
    if completed < total:
        return
    achievement, created = Achievement.objects.get_or_create(
        user=user,
        module=module,
        defaults={"course": module.course, "title": f"Nivel superado: {module.title}"},
    )
    if created:
        notify(
            user,
            f"Nivel superado: {module.title}",
            f"Logro desbloqueado en {module.course.title}.",
            link=f"/courses/course/{module.course.slug}/",
            kind="achievement",
        )
