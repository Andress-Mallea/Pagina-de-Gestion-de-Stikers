import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods

from apps.produccion.dtos import (
    CreateLoteImpresionDTO,
    CreatePedidoProveedorDTO,
    LoteImpresionFilterDTO,
    PedidoProveedorFilterDTO,
)
from apps.produccion.services import ProduccionService
from common.auth import require_roles
from common.errors import ValidationError
from common.pagination import parse_pagination

ALLOWED_PEDIDO_SORTS = ("id", "fecha_pedido", "cantidad", "estado", "creado_en")
ALLOWED_LOTE_SORTS = ("id", "fecha_lote", "cantidad", "creado_en")
ALLOWED_ALERTA_SORTS = ("id", "titulo", "stock_actual", "stock_minimo", "deficit", "tipo_demanda")


def get_produccion_service() -> ProduccionService:
    return ProduccionService()


def _parse_json_body(request) -> dict:
    if not request.body:
        return {}
    data = json.loads(request.body.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return data


@require_roles("PRODUCTOR", "ADMIN")
def _list_pedidos(request):
    filters = PedidoProveedorFilterDTO.from_query(request.GET)
    pagination = parse_pagination(request.GET, allowed_sorts=ALLOWED_PEDIDO_SORTS, default_sort="fecha_pedido")
    return JsonResponse(get_produccion_service().list_pedidos_proveedor(filters, pagination), status=200)


@require_roles("PRODUCTOR")
def _create_pedido(request):
    dto = CreatePedidoProveedorDTO.from_dict(_parse_json_body(request))
    created = get_produccion_service().create_pedido_proveedor(dto, actor=request.auth_user)
    return JsonResponse(created, status=201)


@require_http_methods(["GET", "POST"])
def pedidos_proveedor_view(request):
    if request.method == "GET":
        return _list_pedidos(request)
    return _create_pedido(request)


@require_roles("PRODUCTOR", "ADMIN")
def _list_lotes(request):
    filters = LoteImpresionFilterDTO.from_query(request.GET)
    pagination = parse_pagination(request.GET, allowed_sorts=ALLOWED_LOTE_SORTS, default_sort="fecha_lote")
    return JsonResponse(get_produccion_service().list_lotes_impresion(filters, pagination), status=200)


@require_roles("PRODUCTOR")
def _create_lote(request):
    dto = CreateLoteImpresionDTO.from_dict(_parse_json_body(request))
    created = get_produccion_service().create_lote_impresion(dto, actor=request.auth_user)
    return JsonResponse(created, status=201)


@require_http_methods(["GET", "POST"])
def lotes_impresion_view(request):
    if request.method == "GET":
        return _list_lotes(request)
    return _create_lote(request)


@require_GET
@require_roles("PRODUCTOR", "GESTOR_INVENTARIO", "ADMIN")
def alertas_stock_view(request):
    raw_cat = request.GET.get("categoria_id")
    categoria_id = None
    if raw_cat:
        try:
            categoria_id = int(raw_cat)
        except ValueError as exc:
            raise ValidationError("categoria_id debe ser un entero.", "CAMPO_INVALIDO", "categoria_id") from exc

    tipo_demanda = request.GET.get("tipo_demanda", "").strip().upper() or None
    if tipo_demanda and tipo_demanda not in ("REGULAR", "FAVORITO"):
        raise ValidationError("tipo_demanda debe ser REGULAR o FAVORITO.", "TIPO_DEMANDA_INVALIDO", "tipo_demanda")

    pagination = parse_pagination(request.GET, allowed_sorts=ALLOWED_ALERTA_SORTS, default_sort="deficit")
    result = get_produccion_service().list_alertas_stock(
        categoria_id=categoria_id,
        tipo_demanda=tipo_demanda,
        pagination=pagination,
    )
    return JsonResponse(result, status=200)