from django import template
from django.utils.html import json_script

register = template.Library()


@register.simple_tag
def alert_messages_json(messages, element_id="django-alert-messages"):
    """Serialize Django messages for the shared client-side alert queue."""
    payload = [
        {
            "type": message.level_tag or "info",
            "message": str(message),
        }
        for message in messages
    ]
    return json_script(payload, element_id)
