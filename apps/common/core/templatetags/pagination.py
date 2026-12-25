"""Enlaces de paginación que conservan filtros y otros parámetros GET."""

from django import template

register = template.Library()


@register.simple_tag
def page_href(request, page_number, page_param="page", query_keys=None, anchor=""):
    params = request.GET.copy()
    if query_keys:
        allowed = query_keys.split(",")
        for key in list(params):
            if key not in allowed:
                del params[key]
    params[page_param or "page"] = page_number
    return f"?{params.urlencode()}{anchor or ''}"


@register.simple_tag
def page_window(page_obj):
    return [
        number if isinstance(number, int) else None
        for number in page_obj.paginator.get_elided_page_range(
            page_obj.number, on_each_side=1, on_ends=1
        )
    ]
