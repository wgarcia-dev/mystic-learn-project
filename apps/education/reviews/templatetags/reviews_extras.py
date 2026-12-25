from django import template

register = template.Library()

MAX_HEARTS = 5


@register.filter
def heart_slots(value):
    filled = max(0, min(MAX_HEARTS, int(round(float(value or 0)))))
    return tuple(index < filled for index in range(MAX_HEARTS))
