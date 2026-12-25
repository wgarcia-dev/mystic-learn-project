from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.education.courses.models.course import Course
from apps.education.notifications.services import notify
from apps.education.reviews.models.review import Review
from apps.education.reviews.policies import (
    can_delete_comment,
    can_participate_in_course_discussion,
    is_assigned_assistant,
)


@transaction.atomic
def create_course_comment(
    *, actor, course: Course, comment: str, parent=None, lesson=None
) -> Review:
    comment = (comment or "").strip()
    if not comment:
        raise ValidationError("Escribe un comentario antes de publicarlo.")
    if len(comment) > 2000:
        raise ValidationError("El comentario admite hasta 2000 caracteres.")
    if not can_participate_in_course_discussion(actor, course):
        raise PermissionDenied("No tienes permiso para comentar en este curso.")
    if parent is not None and parent.course_id != course.pk:
        raise ValidationError("El comentario padre debe pertenecer al mismo curso.")

    review = Review(
        user=actor,
        course=course,
        comment=comment,
        parent=parent,
        rating=None,
        lesson=lesson,
    )
    review.full_clean()
    review.save()

    if parent is not None and parent.user_id != actor.pk:
        parent_user_id = parent.user_id
        parent_id = parent.pk
        actor_name = actor.username
        course_slug = course.slug
        excerpt = comment[:120]

        def notify_parent():
            from django.contrib.auth import get_user_model

            recipient = get_user_model().objects.filter(pk=parent_user_id).first()
            if recipient:
                notify(
                    recipient,
                    f"{actor_name} respondió tu comentario",
                    f"'{excerpt}'",
                    link=(
                        f"/courses/course/{course_slug}/lesson/{lesson.blocks.first().pk}/#comment-{parent_id}"
                        if lesson and lesson.blocks.exists()
                        else f"/courses/course/{course_slug}/#comment-{parent_id}"
                    ),
                    kind="reply",
                )

        transaction.on_commit(notify_parent)

    return review


@transaction.atomic
def delete_course_comment(*, actor, review: Review) -> None:
    course = review.course
    assigned_assistant = is_assigned_assistant(actor, course)
    reviews = list(
        Review.objects.select_for_update()
        .filter(course_id=course.pk)
        .select_related("user")
    )
    children_by_parent = {}
    for candidate in reviews:
        children_by_parent.setdefault(candidate.parent_id, []).append(candidate)

    subtree = []
    pending = [review.pk]
    by_id = {candidate.pk: candidate for candidate in reviews}
    while pending:
        comment_id = pending.pop()
        comment = by_id.get(comment_id)
        if comment is None:
            continue
        subtree.append(comment)
        pending.extend(child.pk for child in children_by_parent.get(comment_id, []))

    if not subtree or any(
        not can_delete_comment(
            actor,
            comment,
            course=course,
            assigned_assistant=assigned_assistant,
        )
        for comment in subtree
    ):
        raise PermissionDenied("No tiene permiso para eliminar este comentario.")
    review.delete()
