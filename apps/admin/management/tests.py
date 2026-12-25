from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.contrib.staticfiles import finders
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.education.courses.models import Category, Course, Lesson, LessonBlock, Module, Text
from apps.education.enrollments.models import Enrollment
from apps.learning.progress.models import CourseProgress


class DashboardPanelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.admin = user_model.objects.create_superuser(
            username="admin", email="admin@example.test", password=None
        )
        cls.instructor = user_model.objects.create_user(
            username="profesor", first_name="Paula", role=user_model.Role.INSTRUCTOR
        )
        user_model.objects.create_user(username="estudiante", is_active=False)
        Course.objects.create(owner=cls.instructor, title="Introducción a Python")
        Category.objects.bulk_create(
            [
                Category(name=f"Python {number:02}", slug=f"python-{number:02}")
                for number in range(1, 14)
            ],
        )

    def setUp(self):
        self.url = reverse("management:admin_dashboard")
        self.client.force_login(self.admin)

    def test_category_pagination_does_not_carry_other_panel_parameters(self):
        response = self.client.get(
            self.url,
            {"category_q": "Python", "user_q": "Paula", "course_q": "Python"},
            headers={"X-Dashboard-Panel": "categories"},
        )
        self.assertContains(
            response, 'href="?category_q=Python&amp;category_page=2#admin-categories-panel"'
        )
        self.assertNotContains(response, "user_q")
        self.assertNotContains(response, "course_q")
        self.assertNotContains(response, "dashboard-metrics")

    def test_panel_results_return_filtered_counts(self):
        for panel, key, query in (
            ("users", "user_q", "Paula"),
            ("courses", "course_q", "Paula"),
        ):
            with self.subTest(panel=panel):
                response = self.client.get(
                    self.url, {key: query}, headers={"X-Dashboard-Panel": panel}
                )
                self.assertContains(response, 'data-result-count="1"')
                self.assertNotContains(response, "dashboard-metrics")

    def test_full_page_search_still_works_without_javascript(self):
        response = self.client.get(self.url, {"course_q": "Sin coincidencias"})
        self.assertContains(response, "dashboard-metrics")
        self.assertContains(response, "Ningún curso coincide con la búsqueda.")

    def test_dashboard_uses_the_available_shared_and_administration_styles(self):
        response = self.client.get(self.url)
        for stylesheet in ("css/academy.css", "css/administration.css"):
            with self.subTest(stylesheet=stylesheet):
                self.assertIsNotNone(finders.find(stylesheet))
                self.assertContains(response, f'/static/{stylesheet}"')

    def test_panel_requires_admin_permissions(self):
        self.client.force_login(self.instructor)
        response = self.client.get(self.url, headers={"X-Dashboard-Panel": "users"})
        self.assertEqual(response.status_code, 403)

    def test_course_panel_links_to_detail_and_content_management(self):
        course = Course.objects.get(owner=self.instructor)
        response = self.client.get(self.url, headers={"X-Dashboard-Panel": "courses"})
        self.assertContains(response, f'href="{course.get_absolute_url()}"')
        self.assertContains(response, f'href="{course.get_manage_url()}"')

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        EMAIL_ASYNC_DELIVERY=False,
    )
    def test_role_change_sends_one_notice_and_panel_displays_status_and_avatar(self):
        users = get_user_model()
        student = users.objects.create_user(username="luna", email="luna@example.test")
        student.profile.avatar = "avatars/luna.png"
        student.profile.save()

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                student.get_admin_role_url(), {"new_role": users.Role.INSTRUCTOR}
            )
        self.assertTrue(response.json()["data"]["email_queued"])
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [student.email])

        with self.captureOnCommitCallbacks(execute=True):
            repeated = self.client.post(
                student.get_admin_role_url(), {"new_role": users.Role.INSTRUCTOR}
            )
        self.assertFalse(repeated.json()["data"]["changed"])
        self.assertEqual(len(mail.outbox), 1)

        panel = self.client.get(
            self.url, {"user_q": "luna"}, headers={"X-Dashboard-Panel": "users"}
        )
        self.assertContains(panel, "Aviso de rol enviado")
        self.assertContains(panel, "/avatars/luna.png?v=")


class RoleBoundaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.root = users.objects.create_superuser("raiz", "root@example.test", None)
        cls.admin = users.objects.create_user(username="gestor", role=users.Role.ADMIN)
        cls.peer = users.objects.create_user(username="otrogestor", role=users.Role.ADMIN)
        cls.instructor = users.objects.create_user(username="docente", role=users.Role.INSTRUCTOR)
        cls.assistant = users.objects.create_user(username="ayudante", role=users.Role.ASSISTANT)
        cls.student = users.objects.create_user(username="alumno")
        cls.course = Course.objects.create(owner=cls.root, title="Curso de prueba")
        cls.course.assistants.add(cls.assistant)
        module = Module.objects.create(course=cls.course, title="Nivel")
        lesson = Lesson.objects.create(module=module, title="Lección", is_published=True)
        text = Text.objects.create(owner=cls.root, title="Bloque", content="Contenido")
        cls.block = LessonBlock.objects.create(
            lesson=lesson, content_type=ContentType.objects.get_for_model(Text), object_id=text.pk
        )

    def test_management_and_learning_follow_course_permissions(self):
        for actor, can_manage in (
            (self.root, True), (self.admin, True), (self.assistant, False)
        ):
            with self.subTest(actor=actor.username):
                self.client.force_login(actor)
                self.assertEqual(
                    self.client.get(self.course.get_manage_url()).status_code,
                    200 if can_manage else 403,
                )
                self.assertRedirects(
                    self.client.get(self.block.get_absolute_url()), self.block.get_preview_url()
                )
                self.assertEqual(self.client.post(self.block.get_absolute_url()).status_code, 403)
        self.assertFalse(CourseProgress.objects.filter(course=self.course).exists())

        self.client.force_login(self.instructor)
        self.assertEqual(self.client.get(self.block.get_preview_url()).status_code, 403)
        self.assertEqual(self.client.get(self.course.get_manage_url()).status_code, 403)

        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.block.get_absolute_url()).status_code, 403)
        Enrollment.objects.create(user=self.student, course=self.course)
        self.assertEqual(self.client.get(self.block.get_absolute_url()).status_code, 200)
        self.assertEqual(self.client.get(self.block.get_preview_url()).status_code, 403)

    def test_admin_cannot_create_promote_or_modify_administrators(self):
        self.client.force_login(self.admin)
        role = get_user_model().Role
        operations = (
            (reverse("management:user_create"), {
                "username": "nuevogestor", "email": "new@example.test", "role": role.ADMIN
            }),
            (self.student.get_admin_role_url(), {"new_role": role.ADMIN}),
            (self.peer.get_admin_role_url(), {"new_role": role.STUDENT}),
            (self.peer.get_admin_status_url(), {"active": "false", "reason": "Motivo de prueba"}),
            (self.peer.get_admin_delete_url(), {
                "confirmation": self.peer.username, "reason": "Motivo de prueba"
            }),
        )
        for url, data in operations:
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url, data).status_code, 400)
        self.assertFalse(get_user_model().objects.filter(username="nuevogestor").exists())
        self.peer.refresh_from_db()
        self.assertTrue(self.peer.is_active)
        self.assertEqual(self.peer.role, role.ADMIN)

    def test_superuser_can_manage_regular_admin_but_campus_protects_superusers(self):
        self.client.force_login(self.root)
        role = get_user_model().Role
        self.assertEqual(
            self.client.post(self.student.get_admin_role_url(), {"new_role": role.ADMIN}).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(self.peer.get_admin_delete_url(), {
                "confirmation": self.peer.username, "reason": "Motivo de prueba"
            }).status_code,
            200,
        )
        other_root = get_user_model().objects.create_superuser(
            "otraraiz", "other-root@example.test", None
        )
        self.assertEqual(
            self.client.post(other_root.get_admin_role_url(), {"new_role": role.STUDENT}).status_code,
            400,
        )
