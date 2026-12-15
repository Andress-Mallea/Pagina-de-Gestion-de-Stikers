import json

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST

from apps.inventario.dtos import (
    ConteoFilterDTO,
    CreateConteoFeriaDTO,
    CreateMermaDTO,
    InternalStockMovementDTO,
    MermaFilterDTO,
    UpdateConteoFeriaDTO,
)
from apps.inventario.services import InventarioService
from common.auth import require_internal_secret, require_roles
from common.errors import ValidationError
from common.pagination import parse_pagination

ALLOWED_CONTEO_SORTS = ("id", "cantidad_inicial", "cantidad_final", "registrado_en")
ALLOWED_MERMA_SORTS = ("id", "cantidad", "tipo_resolucion", "precio_liquidacion", "registrado_en")


def get_inventario_service() -> InventarioService:
    return InventarioService()


def _parse_json_body(request) -> dict:
    if not request.body:
        return {}
    data = json.loads(request.body.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return data


@require_roles("GESTOR_INVENTARIO", "ADMIN")
def _list_conteos(request, feria_id: int):
    filters = ConteoFilterDTO.from_query(request.GET)
    pagination = parse_pagination(request.GET, allowed_sorts=ALLOWED_CONTEO_SORTS, default_sort="registrado_en")
    return JsonResponse(get_inventario_service().list_conteos(feria_id, filters, pagination), status=200)


@require_roles("GESTOR_INVENTARIO")
def _create_conteo(request, feria_id: int):
    dto = CreateConteoFeriaDTO.from_dict(_parse_json_body(request))
    created = get_inventario_service().create_conteo(feria_id, dto, actor=request.auth_user)
    return JsonResponse(created, status=201)


@require_http_methods(["GET", "POST"])
def conteos_collection_view(request, feria_id: int):
    if request.method == "GET":
        return _list_conteos(request, feria_id)
    return _create_conteo(request, feria_id)


@require_http_methods(["PATCH"])
@require_roles("GESTOR_INVENTARIO")
def conteo_detail_view(request, feria_id: int, conteo_id: int):
    dto = UpdateConteoFeriaDTO.from_dict(_parse_json_body(request))
    updated = get_inventario_service().update_conteo(feria_id, conteo_id, dto)
    return JsonResponse(updated, status=200)


@require_roles("GESTOR_INVENTARIO", "ADMIN")
def _list_mermas(request):
    filters = MermaFilterDTO.from_query(request.GET)
    pagination = parse_pagination(request.GET, allowed_sorts=ALLOWED_MERMA_SORTS, default_sort="registrado_en")
    return JsonResponse(get_inventario_service().list_mermas(filters, pagination), status=200)


@require_roles("GESTOR_INVENTARIO")
def _create_merma(request):
    dto = CreateMermaDTO.from_dict(_parse_json_body(request))
    created = get_inventario_service().create_merma(dto, actor=request.auth_user)
    return JsonResponse(created, status=201)


@require_http_methods(["GET", "POST"])
def mermas_collection_view(request):
    if request.method == "GET":
        return _list_mermas(request)
    return _create_merma(request)


@require_POST
@require_internal_secret
def internal_stock_movement_view(request):
    dto = InternalStockMovementDTO.from_dict(_parse_json_body(request))
    result = get_inventario_service().apply_internal_stock_movement(dto)
    return JsonResponse(result, status=200)