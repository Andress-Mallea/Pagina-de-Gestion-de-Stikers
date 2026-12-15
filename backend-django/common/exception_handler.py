import json
from django.http import JsonResponse
from common.errors import AppError, ValidationError


class DomainExceptionMiddleware:
    """Manejador centralizado único para excepciones de dominio en Django."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, _request, exception):
        if isinstance(exception, AppError):
            return JsonResponse(exception.to_dict(), status=exception.status_code)

        if isinstance(exception, json.JSONDecodeError):
            err = ValidationError(
                mensaje="El cuerpo de la petición no es un JSON válido.",
                codigo="JSON_INVALIDO",
            )
            return JsonResponse(err.to_dict(), status=err.status_code)

        return None