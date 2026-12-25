from apps.education.reviews.models.review import Review
from django.core.paginator import Paginator


def get_course_threads(course, lesson=None) -> list[Review]:
    """Build an arbitrary-depth tree from one author/profile query."""
    all_reviews = list(
        Review.objects.filter(course=course, lesson=lesson)
        .select_related("user", "user__profile")
        .order_by("-created_at")
    )

    course._prefetched_objects_cache = getattr(course, "_prefetched_objects_cache", {})
    if lesson is None:
        course._prefetched_objects_cache["reviews"] = all_reviews

    roots = []
    children_map = {}
    for review in all_reviews:
        review.course = course
        review.thread_children = []
        if review.parent_id is None:
            roots.append(review)
        else:
            children_map.setdefault(review.parent_id, []).append(review)

    by_id = {review.pk: review for review in all_reviews}
    for parent_id, children in children_map.items():
        parent = by_id.get(parent_id)
        if parent is not None:
            parent.thread_children = sorted(children, key=lambda item: item.created_at)

    roots.sort(key=lambda item: item.created_at, reverse=True)
    return roots


def get_course_threads_page(course, *, lesson=None, page=None, per_page=10):
    """Pagina raíces y carga solo sus descendientes, una consulta por profundidad."""
    base = Review.objects.filter(course=course, lesson=lesson)
    roots = base.filter(parent__isnull=True).select_related(
        "user", "user__profile"
    ).order_by("-created_at", "-pk")
    root_page = Paginator(roots, per_page).get_page(page)
    visible = list(root_page.object_list)
    for review in visible:
        review.course = course
        review.thread_children = []

    by_id = {review.pk: review for review in visible}
    frontier = list(by_id)
    while frontier:
        children = list(
            base.filter(parent_id__in=frontier)
            .select_related("user", "user__profile")
            .order_by("created_at", "pk")
        )
        frontier = []
        for child in children:
            if child.pk in by_id:
                continue
            child.course = course
            child.thread_children = []
            parent = by_id.get(child.parent_id)
            if parent is not None:
                parent.thread_children.append(child)
                by_id[child.pk] = child
                frontier.append(child.pk)
    return root_page, visible


def get_comment_depth(course, review: Review) -> int:
    """Calculate logical depth with one query, including a newly saved node."""
    parents = dict(
        Review.objects.filter(course_id=course.pk).values_list("pk", "parent_id")
    )
    depth = 0
    parent_id = parents.get(review.pk)
    visited = set()
    while parent_id is not None and parent_id not in visited:
        visited.add(parent_id)
        depth += 1
        parent_id = parents.get(parent_id)
    return depth
