import datetime as dt

from django.db.models import Avg, Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.education.courses.models import Lesson
from apps.education.enrollments.models import Enrollment
from apps.learning.analytics.models import LearningEvent, LearningSession
from apps.learning.progress.models import CourseProgress


def _date_range(queryset, *, start: dt.date | None, end: dt.date | None):
    if start:
        queryset = queryset.filter(
            started_at__gte=timezone.make_aware(dt.datetime.combine(start, dt.time.min))
        )
    if end:
        queryset = queryset.filter(
            started_at__lte=timezone.make_aware(dt.datetime.combine(end, dt.time.max))
        )
    return queryset


def _rate(numerator, denominator):
    return round(numerator / denominator * 100, 1) if denominator else None


def get_course_analytics(
    course, *, start: dt.date | None = None, end: dt.date | None = None
) -> dict:
    """Return honest, JSON-safe metrics with a query count independent of lessons."""
    lessons = list(
        Lesson.objects.filter(module__course=course, is_published=True)
        .select_related("module")
        .order_by("module__order", "order", "pk")
    )
    lesson_ids = [lesson.pk for lesson in lessons]
    sessions = _date_range(
        LearningSession.objects.filter(lesson_id__in=lesson_ids), start=start, end=end
    )
    enrollments = Enrollment.objects.filter(course=course)
    total_students = enrollments.count()
    completed_progress = CourseProgress.objects.filter(
        course=course,
        user_id__in=enrollments.values("user_id"),
        status=CourseProgress.StatusChoices.COMPLETED,
    )
    if start:
        completed_progress = completed_progress.filter(
            updated_at__gte=timezone.make_aware(dt.datetime.combine(start, dt.time.min))
        )
    if end:
        completed_progress = completed_progress.filter(
            updated_at__lte=timezone.make_aware(dt.datetime.combine(end, dt.time.max))
        )
    completed_count = completed_progress.count()
    summary = sessions.aggregate(
        session_count=Count("pk"),
        sample_size=Count("user_id", distinct=True),
        completed_sessions=Count("pk", filter=Q(completed_at__isnull=False)),
        abandoned_sessions=Count(
            "pk", filter=Q(ended_at__isnull=False, completed_at__isnull=True)
        ),
        average_active_seconds=Avg("active_seconds"),
    )
    total_events = LearningEvent.objects.filter(session__in=sessions).count()
    lesson_rows = {
        row["lesson_id"]: row
        for row in sessions.values("lesson_id").annotate(
            completed=Count(
                "user_id", filter=Q(completed_at__isnull=False), distinct=True
            ),
            started=Count("user_id", distinct=True),
            abandoned=Count(
                "pk", filter=Q(ended_at__isnull=False, completed_at__isnull=True)
            ),
            average_active_seconds=Avg("active_seconds"),
        )
    }
    module_lesson_ids = {}
    for lesson in lessons:
        module_lesson_ids.setdefault(lesson.module_id, set()).add(lesson.pk)
    module_users = {}
    module_completed_lessons = {}
    for row in sessions.values(
        "lesson__module_id", "lesson_id", "user_id", "completed_at"
    ).iterator(chunk_size=1000):
        module_id = row["lesson__module_id"]
        module_users.setdefault(module_id, set()).add(row["user_id"])
        if row["completed_at"] is not None:
            module_completed_lessons.setdefault((module_id, row["user_id"]), set()).add(
                row["lesson_id"]
            )
    module_rows = {}
    for module_id, required_lessons in module_lesson_ids.items():
        users = module_users.get(module_id, set())
        module_rows[module_id] = {
            "started": len(users),
            "completed": sum(
                required_lessons
                <= module_completed_lessons.get((module_id, user_id), set())
                for user_id in users
            ),
        }
    timeline = [
        {"date": row["date"].isoformat(), "sessions": row["sessions"]}
        for row in sessions.annotate(date=TruncDate("started_at"))
        .values("date")
        .annotate(sessions=Count("pk"))
        .order_by("date")
    ]
    modules = []
    for lesson in lessons:
        if not modules or modules[-1]["id"] != lesson.module_id:
            module_row = module_rows.get(lesson.module_id, {})
            modules.append(
                {
                    "id": lesson.module_id,
                    "title": lesson.module.title,
                    "started": module_row.get("started", 0),
                    "completed": module_row.get("completed", 0),
                    "lessons": [],
                }
            )
        row = lesson_rows.get(lesson.pk, {})
        modules[-1]["lessons"].append(
            {
                "id": lesson.pk,
                "title": lesson.title,
                "completed": row.get("completed", 0),
                "started": row.get("started", 0),
                "abandoned": row.get("abandoned", 0),
                "average_active_seconds": round(row["average_active_seconds"])
                if row.get("average_active_seconds") is not None
                else None,
            }
        )
    count = summary["session_count"]
    average = summary["average_active_seconds"]
    return {
        "period": {
            "start": start.isoformat() if start else None,
            "end": end.isoformat() if end else None,
        },
        "total_students": total_students,
        "completed_count": completed_count,
        "completion_rate": _rate(completed_count, total_students),
        "total_lessons": len(lessons),
        "total_events": total_events,
        "sample_size": summary["sample_size"],
        "session_count": count,
        "average_active_seconds": round(average) if average is not None else None,
        "session_completion_rate": _rate(summary["completed_sessions"], count),
        "abandon_rate": _rate(summary["abandoned_sessions"], count),
        "timeline": timeline,
        "chart_data": {
            "completion": [completed_count, max(total_students - completed_count, 0)],
            "lesson_labels": [lesson.title for lesson in lessons],
            "lesson_values": [
                lesson_rows.get(lesson.pk, {}).get("completed", 0) for lesson in lessons
            ],
            "lesson_average_seconds": [
                round(lesson_rows[lesson.pk]["average_active_seconds"])
                if lesson.pk in lesson_rows
                and lesson_rows[lesson.pk]["average_active_seconds"] is not None
                else None
                for lesson in lessons
            ],
            "lesson_abandonment": [
                lesson_rows.get(lesson.pk, {}).get("abandoned", 0) for lesson in lessons
            ],
            "module_labels": [module["title"] for module in modules],
            "module_started": [module["started"] for module in modules],
            "module_completed": [module["completed"] for module in modules],
            "timeline_labels": [entry["date"] for entry in timeline],
            "timeline_sessions": [entry["sessions"] for entry in timeline],
        },
        "module_analytics": modules,
    }


def get_platform_learning_metrics(
    *, start: dt.date | None = None, end: dt.date | None = None
) -> dict:
    sessions = _date_range(LearningSession.objects.all(), start=start, end=end)
    summary = sessions.aggregate(
        total_sessions=Count("pk"),
        total_users=Count("user_id", distinct=True),
        completed_sessions=Count("pk", filter=Q(completed_at__isnull=False)),
        abandoned_sessions=Count(
            "pk", filter=Q(ended_at__isnull=False, completed_at__isnull=True)
        ),
        avg_active_seconds=Avg("active_seconds"),
    )
    total = summary["total_sessions"]
    average = summary["avg_active_seconds"]
    return {
        "total_sessions": total,
        "total_users": summary["total_users"],
        "completed_sessions": summary["completed_sessions"],
        "overall_completion_rate": _rate(summary["completed_sessions"], total),
        "total_events": LearningEvent.objects.filter(session__in=sessions).count(),
        "avg_active_seconds": round(average) if average is not None else None,
        "abandon_rate": _rate(summary["abandoned_sessions"], total),
        "sample_size": total,
    }
