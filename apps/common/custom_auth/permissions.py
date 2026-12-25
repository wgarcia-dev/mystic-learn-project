from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

User = get_user_model()


class RoleRequiredMixin(UserPassesTestMixin):
    """Garantiza que solo los roles permitidos accedan a la vista."""

    allowed_roles = None

    def test_func(self):
        user = self.request.user
        if not user.is_authenticated:
            return False

        if user.is_superuser:
            return True

        return self.allowed_roles and user.role in self.allowed_roles

    def handle_no_permission(self):
        # Los visitantes anónimos deben ir al login; los autenticados
        # sin el rol adecuado reciben un 403.
        if not self.request.user.is_authenticated:
            return redirect_to_login(
                self.request.get_full_path(),
                self.get_login_url(),
                self.get_redirect_field_name(),
            )
        raise PermissionDenied("No tienes permiso para acceder a esta sección.")


class StudentRequiredMixin(RoleRequiredMixin):
    allowed_roles = [User.Role.STUDENT]
