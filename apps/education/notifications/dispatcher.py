"""Best-effort delivery off the request thread; durable outbox remains retryable."""

import logging
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.db import close_old_connections

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mystic-email")
logger = logging.getLogger(__name__)


def _deliver(delivery_id):
    from .email_services import send_outbound_email

    close_old_connections()
    try:
        send_outbound_email(delivery_id)
    except Exception:
        logger.exception("Outbound email %s remains queued for retry", delivery_id)
    finally:
        close_old_connections()


def dispatch_email(delivery_id):
    if getattr(settings, "EMAIL_ASYNC_DELIVERY", True):
        _executor.submit(_deliver, delivery_id)
    else:
        _deliver(delivery_id)
