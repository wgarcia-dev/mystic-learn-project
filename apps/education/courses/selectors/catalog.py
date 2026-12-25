from django.db.models import Avg, Count, FloatField, Q, QuerySet, Value
from django.db.models.functions import Coalesce

from apps.education.courses.models import Category, Course


def filter_courses(
    *,
    query: str | None = None,
    category_slug: str | None = None,
    level: str | None = None,
    price_kind: str | None = None,
    sort: str | None = None,
    page: int = 1,
) -> QuerySet:
    """Filter and annotate the catalog queryset."""
    queryset = Course.objects.select_related("owner").prefetch_related(
        "categories", "modules"
    )
    if query:
        queryset = queryset.filter(
            Q(title__icontains=query) | Q(overview__icontains=query)
        )
    if category_slug:
        queryset = queryset.filter(categories__slug=category_slug).distinct()
    if level:
        queryset = queryset.filter(level=level)
    if price_kind == "free":
        queryset = queryset.filter(price=0)
    elif price_kind == "paid":
        queryset = queryset.filter(price__gt=0)

    queryset = queryset.annotate(
        total_contents=Count("modules__lessons", distinct=True),
        average_rating=Coalesce(
            Avg(
                "reviews__rating",
                filter=Q(
                    reviews__parent__isnull=True,
                    reviews__rating__isnull=False,
                ),
            ),
            Value(0.0),
            output_field=FloatField(),
        ),
    )
    if sort == "price_asc":
        return queryset.order_by("price", "-created_at")
    if sort == "price_desc":
        return queryset.order_by("-price", "-created_at")
    if sort == "popular":
        return queryset.annotate(
            enrollment_count=Count("enrollments", distinct=True)
        ).order_by("-enrollment_count", "-created_at")
    if sort == "rating":
        return queryset.order_by("-average_rating", "-created_at")
    return queryset.order_by("-created_at")


def get_categories_with_course_count() -> QuerySet:
    return Category.objects.annotate(
        course_count=Count("course_categories", distinct=True)
    ).order_by("name")


def get_price_kind_counts() -> dict:
    total = Course.objects.count()
    free = Course.objects.filter(price=0).count()
    return {"total": total, "free": free, "paid": total - free}


def get_catalog_filters() -> dict:
    categories = get_categories_with_course_count()
    price_kinds = get_price_kind_counts()
    return {
        "categories": [
            {"slug": item.slug, "name": item.name, "course_count": item.course_count}
            for item in categories
        ],
        "price_kinds": {
            "free": {"label": "Gratis", "count": price_kinds["free"]},
            "paid": {"label": "Pago", "count": price_kinds["paid"]},
        },
    }
