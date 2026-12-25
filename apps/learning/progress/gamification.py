"""Gamificación global del jugador: XP, ranking y niveles de jugador.

El XP se deriva del progreso real para que siempre sea consistente:
- 10 XP por cada lección completada (CompletedLesson).
- 60 XP por cada nivel superado (Achievement).
- 120 XP por cada curso completado (Certificate).
"""

from django.contrib.auth import get_user_model
from django.db.models import Count, F, IntegerField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from apps.learning.certificates.models import Certificate
from apps.learning.progress.models.achievement import Achievement
from apps.learning.progress.models.progress_tracking import CompletedLesson

XP_PER_CONTENT = 10
XP_PER_ACHIEVEMENT = 60
XP_PER_CERTIFICATE = 120

LEVEL_BOUNDARIES = [
    (0, "Novato"),
    (250, "Aprendiz"),
    (750, "Jugador"),
    (1500, "Explorador"),
    (2500, "Gladiador"),
    (4000, "Veterano"),
    (6000, "Leyenda"),
    (8500, "Maestro"),
    (12000, "Inmortal"),
]


def player_level(xp):
    """Devuelve (nivel, nombre) según el XP acumulado del jugador."""
    level = 1
    name = LEVEL_BOUNDARIES[0][1]
    for boundary, label in LEVEL_BOUNDARIES:
        if xp >= boundary:
            level += 1 if boundary else 0
            name = label
    return level, name


def xp_breakdown(user):
    """Desglose de XP del usuario (lecciones, niveles, certificados)."""
    return {
        "lessons": CompletedLesson.objects.filter(user=user).aggregate(
            total=Sum("awarded_xp")
        )["total"]
        or 0,
        "achievements": Achievement.objects.filter(user=user).count()
        * XP_PER_ACHIEVEMENT,
        "certificates": Certificate.objects.filter(user=user).count()
        * XP_PER_CERTIFICATE,
    }


def user_xp(user):
    total = 0
    for value in xp_breakdown(user).values():
        total += value
    return total


def ranked_students():
    """Estudiantes con XP calculado en SQL y orden estable para paginar."""
    User = get_user_model()
    lessons = CompletedLesson.objects.filter(user_id=OuterRef("pk")).order_by().values("user_id")
    achievements = Achievement.objects.filter(user_id=OuterRef("pk")).order_by().values("user_id")
    certificates = Certificate.objects.filter(user_id=OuterRef("pk")).order_by().values("user_id")
    zero = Value(0, output_field=IntegerField())

    return (
        User.objects.filter(is_active=True, role=User.Role.STUDENT)
        .select_related("profile")
        .annotate(
            lesson_count=Coalesce(Subquery(lessons.annotate(n=Count("pk")).values("n")[:1]), zero),
            lesson_xp=Coalesce(Subquery(lessons.annotate(total=Sum("awarded_xp")).values("total")[:1]), zero),
            achievement_count=Coalesce(Subquery(achievements.annotate(n=Count("pk")).values("n")[:1]), zero),
            certificate_count=Coalesce(Subquery(certificates.annotate(n=Count("pk")).values("n")[:1]), zero),
        )
        .annotate(
            total_xp=F("lesson_xp")
            + F("achievement_count") * XP_PER_ACHIEVEMENT
            + F("certificate_count") * XP_PER_CERTIFICATE
        )
        .order_by("-total_xp", "username", "pk")
    )


def xp_leaderboard(limit=10):
    """Compatibilidad: primeros estudiantes como (usuario, XP, desglose)."""
    return [
        (
            student,
            student.total_xp,
            {
                "lessons": student.lesson_count,
                "achievements": student.achievement_count,
                "certificates": student.certificate_count,
            },
        )
        for student in ranked_students()[:limit]
    ]


def user_rank(user):
    """Posición del usuario en el ranking global. Devuelve (pos, xp) o (None, 0)."""
    if not user or not user.is_authenticated:
        return None, 0

    if not user.is_active or user.role != user.Role.STUDENT:
        return None, user_xp(user)

    xp = ranked_students().filter(pk=user.pk).values_list("total_xp", flat=True).first()
    if xp is None:
        return None, user_xp(user)
    ahead = ranked_students().filter(
        Q(total_xp__gt=xp) | Q(total_xp=xp, username__lt=user.username)
    ).count()
    return ahead + 1, xp
