import json

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods

from apps.admin_panel.dtos import (
    AdminInventarioFilterDTO,
    AdminUsuarioFilterDTO,
    UpdateUsuarioAdminDTO,
)
from apps.admin_panel.services import AdminPanelService
from common.auth import require_roles
from common.errors import ValidationError
from common.pagination import parse_pagination

ALLOWED_INVENTARIO_SORTS = (
    "unidades_vendidas",
    "unidades_merma",
    "stock_actual",
    "deficit",
    "titulo",
    "id",
)
ALLOWED_USUARIO_SORTS = ("id", "nombre", "email", "activo")


def get_admin_panel_service() -> AdminPanelService:
    return AdminPanelService()


def _parse_json_body(request) -> dict:
    if not request.body:
        return {}
    data = json.loads(request.body.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return data


@require_GET
@require_roles("ADMIN")
def inventario_ranking_view(request):
    filters = AdminInventarioFilterDTO.from_query(request.GET)
    pagination = parse_pagination(
        request.GET,
        allowed_sorts=ALLOWED_INVENTARIO_SORTS,
        default_sort="unidades_vendidas",
    )
    result = get_admin_panel_service().get_inventario_ranking(filters, pagination)
    return JsonResponse(result, status=200)


@require_GET
@require_roles("ADMIN")
def roles_collection_view(_request):
    return JsonResponse({"items": get_admin_panel_service().list_roles()}, status=200)


@require_GET
@require_roles("ADMIN")
def usuarios_collection_view(request):
    filters = AdminUsuarioFilterDTO.from_query(request.GET)
    pagination = parse_pagination(
        request.GET,
        allowed_sorts=ALLOWED_USUARIO_SORTS,
        default_sort="id",
    )
    result = get_admin_panel_service().list_usuarios(filters, pagination)
    return JsonResponse(result, status=200)


@require_http_methods(["PATCH"])
@require_roles("ADMIN")
def usuario_detail_view(request, user_id: int):
    dto = UpdateUsuarioAdminDTO.from_dict(_parse_json_body(request))
    updated = get_admin_panel_service().update_usuario(user_id, dto, actor=request.auth_user)
    return JsonResponse(updated, status=200)