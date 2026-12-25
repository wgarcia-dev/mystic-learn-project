from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import ListView, View


class NotificationListView(LoginRequiredMixin, ListView):
    """Centro de notificaciones; la lectura se registra al abrir cada aviso."""

    model = None
    template_name = "notifications/notification_list.html"
    context_object_name = "notifications"
    paginate_by = 20

    def get_queryset(self):
        return self.request.user.notifications.all()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["unread_count"] = self.request.user.notifications.filter(
            is_read=False
        ).count()
        return context


class NotificationMarkReadView(LoginRequiredMixin, View):
    """Marca una notificación como leída y redirige a su enlace."""

    def post(self, request, public_id=None, pk=None):
        return self._mark_and_redirect(request, public_id, pk)

    def _mark_and_redirect(self, request, public_id=None, pk=None):
        notification = (
            request.user.notifications.filter(public_id=public_id).first()
            if public_id
            else None
        )
        if not notification and pk:
            notification = request.user.notifications.filter(pk=pk).first()
        if not notification:
            messages.error(request, "La notificación ya no existe.")
            return redirect("notifications:list")
        notification.mark_read()
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse(
                {
                    "success": True,
                    "unread_count": request.user.notifications.filter(
                        is_read=False
                    ).count(),
                }
            )
        if notification.link and url_has_allowed_host_and_scheme(
            notification.link,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return redirect(notification.link)
        return redirect("notifications:list")


class NotificationCountView(LoginRequiredMixin, View):
    def get(self, request):
        response = JsonResponse(
            {"unread_count": request.user.notifications.filter(is_read=False).count()}
        )
        response["Cache-Control"] = "no-store"
        return response
