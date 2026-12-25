import hashlib
import hmac
import json
import time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from apps.commerce.payments.models import Payment
from apps.education.courses.models.course import Course
from apps.education.enrollments.models.enrollment import Enrollment
from apps.learning.progress.models.progress import CourseProgress


@override_settings(
    STRIPE_WEBHOOK_SECRET="whsec_synthetic_test",
    STRIPE_SECRET_KEY="",
    ALLOW_UNSIGNED_STRIPE_WEBHOOKS=False,
)
class SignedWebhookTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        instructor = user_model.objects.create_user(
            username="webhook-instructor", role="instructor"
        )
        self.student = user_model.objects.create_user(
            username="webhook-student", role="student"
        )
        self.course = Course.objects.create(
            owner=instructor, title="Curso del webhook", price=Decimal("12.00")
        )
        self.payment = Payment.objects.create(
            user=self.student,
            course=self.course,
            amount=Decimal("12.00"),
            stripe_checkout_id="cs_test_webhook",
        )
        self.payload = json.dumps(
            {
                "id": "evt_synthetic_test",
                "object": "event",
                "type": "checkout.session.completed",
                "data": {
                    "object": {
                        "id": "cs_test_webhook",
                        "object": "checkout.session",
                        "payment_status": "paid",
                        "metadata": {"payment_id": str(self.payment.pk)},
                    }
                },
            }
        ).encode()

    def _signed_header(self):
        timestamp = str(int(time.time()))
        message = timestamp.encode() + b"." + self.payload
        signature = hmac.new(
            b"whsec_synthetic_test", message, hashlib.sha256
        ).hexdigest()
        return f"t={timestamp},v1={signature}"

    def test_signed_event_completes_once_and_invalid_signature_is_rejected(self):
        url = "/payments/webhook/"
        invalid = self.client.post(
            url,
            data=self.payload,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE="t=1,v1=invalid",
        )
        self.assertEqual(invalid.status_code, 400)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PENDING)

        for _ in range(2):
            response = self.client.post(
                url,
                data=self.payload,
                content_type="application/json",
                HTTP_STRIPE_SIGNATURE=self._signed_header(),
            )
            self.assertEqual(response.status_code, 200)

        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.COMPLETED)
        self.assertEqual(
            Enrollment.objects.filter(user=self.student, course=self.course).count(), 1
        )
        self.assertEqual(
            CourseProgress.objects.filter(user=self.student, course=self.course).count(),
            1,
        )
