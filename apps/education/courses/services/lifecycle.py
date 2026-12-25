"""Transactional course availability and teaching-team changes."""

from functools import partial

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.education.courses.models import Course
from apps.education.courses.services.builder import _require_structure_permission
from apps.education.notifications.dispatcher import dispatch_email
from apps.education.notifications.email_services import queue_email


def queue_course_notice(user, course, message):
    if not user.email:
        return
    delivery = queue_email(
        recipient=user.email,
        template_key="course_notice",
        context={
            "name": user.get_full_name() or user.username,
            "course_title": course.title,
            "message": message,
        },
        related_object=course,
    )
    transaction.on_commit(partial(dispatch_email, delivery.pk), robust=True)


@transaction.atomic
def save_course_form(*, actor, form):
    course = form.instance
    previous = {}
    if course.pk:
        course = Course.objects.select_for_update().get(pk=course.pk)
        _require_structure_permission(actor, course)
        previous = {user.pk: user for user in course.assistants.all()}
    else:
        form.instance.owner = actor
    course = form.save()
    current = {user.pk: user for user in course.assistants.all()}
    for user_id in previous.keys() - current.keys():
        queue_course_notice(
            previous[user_id],
            course,
            "Tu asignación como ayudante ha finalizado. Ya no tienes acceso al contenido ni a la moderación de este curso.",
        )
    for user_id in current.keys() - previous.keys():
        queue_course_notice(
            current[user_id],
            course,
            "Has sido asignado como ayudante. Puedes consultar el contenido y atender a la comunidad desde tu panel.",
        )
    return course


@transaction.atomic
def set_course_active(*, actor, course, active, reason=""):
    course = Course.objects.select_for_update().get(pk=course.pk)
    _require_structure_permission(actor, course)
    if course.is_active == active:
        return course
    reason = reason.strip()
    if not active and not 10 <= len(reason) <= 1000:
        raise ValidationError("Explica el motivo de la pausa en 10 a 1000 caracteres.")
    course.is_active = active
    course.maintenance_reason = "" if active else reason
    course.save(update_fields=["is_active", "maintenance_reason", "updated_at"])
    message = (
        "El curso vuelve a estar disponible. Puedes continuar donde lo dejaste."
        if active
        else f"El curso está temporalmente en mantenimiento. Tu inscripción y progreso se conservan. Motivo: {reason}"
    )
    for enrollment in course.enrollments.select_related("user"):
        queue_course_notice(enrollment.user, course, message)
    if actor.pk != course.owner_id:
        queue_course_notice(course.owner, course, message)
    return course
