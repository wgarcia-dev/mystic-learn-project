from django.http import JsonResponse


def json_success(*, message, data=None, status=200):
    return JsonResponse(
        {"success": True, "message": message, "errors": {}, "data": data or {}},
        status=status,
    )


def json_error(*, message, errors=None, status=400):
    return JsonResponse(
        {"success": False, "message": message, "errors": errors or {}, "data": {}},
        status=status,
    )
