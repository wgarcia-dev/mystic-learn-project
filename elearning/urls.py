"""
URL configuration for elearning project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from apps.common.core.views import error_403, error_404

handler403 = error_403
handler404 = error_404


def admin_not_found(request):
    return error_404(request)


urlpatterns = [
    path("admin/", admin_not_found),
    path("secret-system-portal-99/", admin.site.urls),
    path(
        "management/",
        include("apps.admin.management.urls", namespace="management"),
    ),
    path(
        "certificates/",
        include("apps.learning.certificates.urls", namespace="certificates"),
    ),
    path("", include("apps.common.core.urls", namespace="core")),
    path("", include("apps.common.custom_auth.urls", namespace="custom_auth")),
    path("payments/", include("apps.commerce.payments.urls", namespace="payments")),
    path(
        "courses/billing/",
        include("apps.commerce.billing.urls", namespace="billing"),
    ),
    path(
        "billing/",
        include("apps.commerce.billing.urls", namespace="billing_legacy"),
    ),
    path("courses/", include("apps.education.courses.urls", namespace="courses")),
    path("reviews/", include("apps.education.reviews.urls", namespace="reviews")),
    path(
        "analytics/",
        include("apps.learning.analytics.urls", namespace="analytics"),
    ),
    path(
        "notifications/",
        include("apps.education.notifications.urls", namespace="notifications"),
    ),
    path(
        "enrollments/",
        include("apps.education.enrollments.urls", namespace="enrollments"),
    ),
    path("progress/", include("apps.learning.progress.urls", namespace="progress")),
    path("accounts/", include("allauth.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += [path("__reload__/", include("django_browser_reload.urls"))]
