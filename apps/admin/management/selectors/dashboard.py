import datetime as dt

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, OuterRef, Q, QuerySet, Subquery, Sum
from django.db.models.functions import TruncMonth

from apps.commerce.payments.models import Payment
from apps.education.courses.models.category import Category
from apps.education.courses.models.course import Course
from apps.education.notifications.models import OutboundEmail
from apps.learning.analytics.selectors import get_platform_learning_metrics

User = get_user_model()


def get_dashboard_metrics() -> dict:
    managed_users = User.objects.filter(is_superuser=False)
    user_metrics = managed_users.aggregate(
        total_users=Count("pk"),
        active_users_count=Count("pk", filter=Q(is_active=True)),
        inactive_users_count=Count("pk", filter=Q(is_active=False)),
        managed_active_users_count=Count("pk", filter=Q(is_active=True)),
        managed_inactive_users_count=Count("pk", filter=Q(is_active=False)),
        managed_users_count=Count("pk"),
    )

    payment_metrics = Payment.objects.filter(status=Payment.Status.COMPLETED).aggregate(
        completed_sales=Count("pk"),
        total_sales=Sum("amount"),
    )

    course_metrics = Course.objects.aggregate(
        total_courses=Count("pk"),
        active_courses=Count("pk", filter=Q(is_active=True)),
        paused_courses=Count("pk", filter=Q(is_active=False)),
    )

    return {
        **user_metrics,
        **course_metrics,
        "total_categories": Category.objects.count(),
        "completed_sales": payment_metrics["completed_sales"],
        "total_sales": payment_metrics["total_sales"] or 0,
    }


def _by_month(queryset: QuerySet, field: str) -> list:
    rows = (
        queryset.annotate(month=TruncMonth(field))
        .values("month")
        .annotate(count=Count("pk"))
        .order_by("month")
    )

    return [
        {
            "month": row["month"].strftime("%Y-%m"),
            "count": row["count"],
        }
        for row in rows
        if row["month"]
    ]


def get_dashboard_series() -> dict:
    return {
        "users_by_month": _by_month(
            User.objects.filter(is_superuser=False),
            "date_joined",
        ),
        "courses_by_state": [
            {
                "is_free": False,
                "count": Course.objects.filter(price__gt=0).count(),
            },
            {
                "is_free": True,
                "count": Course.objects.filter(price=0).count(),
            },
        ],
        "courses_by_level": [
            {
                "level": row["level"],
                "count": row["count"],
            }
            for row in Course.objects.values("level")
            .annotate(count=Count("pk"))
            .order_by("level")
        ],
        "payments_completed_by_month": _by_month(
            Payment.objects.filter(
                status=Payment.Status.COMPLETED, paid_at__isnull=False
            ),
            "paid_at",
        ),
    }


def get_admin_dashboard_metrics(
    *,
    start: dt.date | None = None,
    end: dt.date | None = None,
) -> dict:
    return get_platform_learning_metrics(start=start, end=end)


def get_admin_users(active: bool, search: str = "") -> QuerySet:
    users = User.objects.filter(
        is_active=active,
        is_superuser=False,
    )
    if search:
        users = users.filter(
            Q(username__icontains=search)
            | Q(email__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
        )
    latest_role_email = OutboundEmail.objects.filter(
        template_key="role_changed",
        content_type=ContentType.objects.get_for_model(User),
        object_id=OuterRef("pk"),
        recipient__iexact=OuterRef("email"),
    ).order_by("-created_at", "-pk")
    return users.select_related("profile").annotate(
        role_email_status=Subquery(latest_role_email.values("status")[:1]),
    ).order_by("-date_joined", "-pk")
