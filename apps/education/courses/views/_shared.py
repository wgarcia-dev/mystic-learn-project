from apps.common.core.mixins import (
    CourseOwnerOrAssistantRequiredMixin,
    CourseOwnerRequiredMixin,
)


class CourseOwnerViewMixin(CourseOwnerRequiredMixin):
    """Autoriza administradores e instructores propietarios."""


class CourseOwnerOrAssistantViewMixin(CourseOwnerOrAssistantRequiredMixin):
    """Compatibilidad para vistas de solo lectura y comunidad."""
