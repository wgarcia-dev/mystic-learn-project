import time

from django.conf import settings
from django.contrib.sessions.backends.base import UpdateError
from django.contrib.sessions.exceptions import SessionInterrupted
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponseForbidden
from django.utils.cache import patch_vary_headers
from django.utils.http import http_date

from apps.common.core.views import error_403, error_404


class ErrorPagesMiddleware:
    """Render the shared error pages, including when development DEBUG is on."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Los videos heredados no deben eludir las vistas de transmisión autorizadas.
        from urllib.parse import unquote

        path = unquote(request.path).replace("\\", "/").lower()
        if path.startswith(settings.MEDIA_URL.lower()) and (
            "/courses/videos/" in path
            or "/courses/question_videos/" in path
            or path.endswith((".mp4", ".webm"))
        ):
            return HttpResponseForbidden(
                "Accede al video desde la lección.",
                content_type="text/plain; charset=utf-8",
            )
        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, PermissionDenied):
            return error_403(request, exception)
        if isinstance(exception, Http404):
            return error_404(request, exception)
        return None


class NamespacedSessionMiddleware(SessionMiddleware):
    """Usa un id de sesión distinto para el panel de administración.

    Reemplaza ``django.contrib.sessions.middleware.SessionMiddleware``. En lugar
    de leer siempre ``settings.SESSION_COOKIE_NAME``, selecciona el nombre de la
    cookie según la ruta de la petición, de forma que la consola Django mantenga una
    sesión aislada de la del resto del sitio. Esto evita que iniciar sesión en el
    panel de administración inicie sesión en la aplicación, y viceversa.
    """

    def _session_cookie_name(self, request):
        if request.path.startswith(settings.ADMIN_URL):
            return settings.ADMIN_SESSION_COOKIE_NAME
        return settings.SESSION_COOKIE_NAME

    def process_request(self, request):
        cookie_name = self._session_cookie_name(request)
        request.session_cookie_name = cookie_name
        session_key = request.COOKIES.get(cookie_name)
        request.session = self.SessionStore(session_key)

    def process_response(self, request, response):
        """
        Guarda la sesión y fija/elimina la cookie de sesión correspondiente a la
        ruta atendida, usando el nombre de cookie ya resuelto en process_request.
        """
        try:
            accessed = request.session.accessed
            modified = request.session.modified
            empty = request.session.is_empty()
        except AttributeError:
            return response

        cookie_name = getattr(
            request, "session_cookie_name", settings.SESSION_COOKIE_NAME
        )

        # Primero comprobamos si debemos eliminar la cookie.
        if cookie_name in request.COOKIES and empty:
            response.delete_cookie(
                cookie_name,
                path=settings.SESSION_COOKIE_PATH,
                domain=settings.SESSION_COOKIE_DOMAIN,
                samesite=settings.SESSION_COOKIE_SAMESITE,
            )
            need_vary_cookie = True
        else:
            need_vary_cookie = accessed
            if (modified or settings.SESSION_SAVE_EVERY_REQUEST) and not empty:
                if request.session.get_expire_at_browser_close():
                    max_age = None
                    expires = None
                else:
                    max_age = request.session.get_expiry_age()
                    expires = http_date(time.time() + max_age)
                # Se omite el guardado para respuestas 5xx.
                if response.status_code < 500:
                    try:
                        request.session.save()
                    except UpdateError:
                        raise SessionInterrupted(
                            "The request's session was deleted before the "
                            "request completed. The user may have logged "
                            "out in a concurrent request, for example."
                        )
                    response.set_cookie(
                        cookie_name,
                        request.session.session_key,
                        max_age=max_age,
                        expires=expires,
                        domain=settings.SESSION_COOKIE_DOMAIN,
                        path=settings.SESSION_COOKIE_PATH,
                        secure=settings.SESSION_COOKIE_SECURE or None,
                        httponly=settings.SESSION_COOKIE_HTTPONLY or None,
                        samesite=settings.SESSION_COOKIE_SAMESITE,
                    )
                    need_vary_cookie = True
        if need_vary_cookie:
            patch_vary_headers(response, ("Cookie",))
        return response
