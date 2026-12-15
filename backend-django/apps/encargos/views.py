import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods

from apps.encargos.dtos import CreateEncargoDTO, EncargoFilterDTO, ResolverEncargoDTO
from apps.encargos.services import EncargoService
from common.auth import require_roles
from common.errors import ValidationError
from common.pagination import parse_pagination

ALLOWED_ENCARGO_SORTS = ("id", "estado", "etiqueta_contenido", "creado_en")


def get_encargo_service() -> EncargoService:
    return EncargoService()


def _parse_json_body(request) -> dict:
    if not request.body:
        return {}
    data = json.loads(request.body.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return data


@require_GET
@require_roles("CLIENTE")
def mis_encargos_collection_view(request):
    filters = EncargoFilterDTO.from_query(request.GET)
    pagination = parse_pagination(request.GET, allowed_sorts=ALLOWED_ENCARGO_SORTS, default_sort="creado_en")
    result = get_encargo_service().list_mis_encargos(request.auth_user, filters, pagination)
    return JsonResponse(result, status=200)


@require_GET
@require_roles("CLIENTE")
def mi_encargo_detail_view(request, encargo_id: int):
    result = get_encargo_service().get_mi_encargo(encargo_id, actor=request.auth_user)
    return JsonResponse(result, status=200)


@require_roles("PRODUCTOR", "ADMIN")
def _list_encargos_internos(request):
    filters = EncargoFilterDTO.from_query(request.GET)
    pagination = parse_pagination(request.GET, allowed_sorts=ALLOWED_ENCARGO_SORTS, default_sort="creado_en")
    result = get_encargo_service().list_encargos_internos(filters, pagination)
    return JsonResponse(result, status=200)


@require_roles("CLIENTE")
def _create_encargo(request):
    dto = CreateEncargoDTO.from_dict(_parse_json_body(request))
    created = get_encargo_service().create_encargo(dto, actor=request.auth_user)
    return JsonResponse(created, status=201)


@require_http_methods(["GET", "POST"])
def encargos_collection_view(request):
    if request.method == "GET":
        return _list_encargos_internos(request)
    return _create_encargo(request)


@require_http_methods(["PATCH"])
@require_roles("PRODUCTOR")
def encargo_estado_view(request, encargo_id: int):
    dto = ResolverEncargoDTO.from_dict(_parse_json_body(request))
    updated = get_encargo_service().resolver_encargo(encargo_id, dto, actor=request.auth_user)
    return JsonResponse(updated, status=200)


@require_http_methods(["PATCH"])
@require_roles("CLIENTE", "PRODUCTOR")
def encargo_cancelar_view(request, encargo_id: int):
    updated = get_encargo_service().cancelar_encargo(encargo_id, actor=request.auth_user)
    return JsonResponse(updated, status=200)