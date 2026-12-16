from io import BytesIO
import json
from django.http.multipartparser import MultiPartParser
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET, require_http_methods

from apps.catalogo.dtos import (
    CatalogoPublicoFilterDTO,
    CreateDisenoDTO,
    DisenoFilterDTO,
    GrantConsentDTO,
    UpdateDisenoDTO,
    UpdateCategoriaPrecioDTO,
)
from apps.catalogo.services import CatalogoService
from common.auth import require_roles
from common.errors import ValidationError
from common.pagination import parse_pagination

ALLOWED_DISENOS_SORTS = ("id", "titulo", "stock_actual", "stock_minimo", "tipo_demanda", "creado_en")
ALLOWED_CATALOGO_SORTS = ("id", "titulo", "creado_en")


def get_catalogo_service() -> CatalogoService:
    return CatalogoService()


def _parse_json_body(request) -> dict:
    if not request.body:
        return {}
    data = json.loads(request.body.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return data
def _extract_payload_and_files(request) -> tuple[dict, dict]:
    content_type = (request.content_type or "").lower()
    if content_type.startswith("multipart/form-data"):
        if request.method == "POST":
            return request.POST.dict(), request.FILES
        post_data, files_data = MultiPartParser(
            request.META,
            BytesIO(request.body),
            request.upload_handlers,
        ).parse()
        return post_data.dict(), files_data

    if not request.body:
        return {}, {}
    try:
        parsed = json.loads(request.body.decode("utf-8"))
    except ValueError as exc:
        raise ValidationError("El cuerpo JSON es inválido.", "JSON_INVALIDO") from exc
    if not isinstance(parsed, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return parsed, {}

@require_GET
def catalogo_publico_view(request):
    filters = CatalogoPublicoFilterDTO.from_query(request.GET)
    pagination = parse_pagination(request.GET, allowed_sorts=ALLOWED_CATALOGO_SORTS, default_sort="creado_en")
    result = get_catalogo_service().list_catalogo_publico(filters, pagination)
    return JsonResponse(result, status=200)


@require_roles("PRODUCTOR", "GESTOR_INVENTARIO", "ADMIN")
def _list_disenos(request):
    filters = DisenoFilterDTO.from_query(request.GET)
    pagination = parse_pagination(request.GET, allowed_sorts=ALLOWED_DISENOS_SORTS, default_sort="creado_en")
    result = get_catalogo_service().list_disenos(filters, pagination)
    return JsonResponse(result, status=200)


@require_roles("PRODUCTOR", "GESTOR_INVENTARIO")
def _create_diseno(request):
    data, files = _extract_payload_and_files(request)
    dto = CreateDisenoDTO.from_request_data(data, files)
    created = get_catalogo_service().create_diseno(dto, actor=request.auth_user)
    return JsonResponse(created, status=201)


@require_http_methods(["GET", "POST"])
def disenos_collection_view(request):
    if request.method == "GET":
        return _list_disenos(request)
    return _create_diseno(request)


@require_roles("PRODUCTOR", "GESTOR_INVENTARIO", "ADMIN")
def _get_diseno(request, diseno_id: int):
    return JsonResponse(get_catalogo_service().get_diseno(diseno_id), status=200)


@require_roles("PRODUCTOR", "GESTOR_INVENTARIO", "ADMIN")
def _patch_diseno(request, diseno_id: int):
    data, files = _extract_payload_and_files(request)
    dto = UpdateDisenoDTO.from_request_data(data, files)
    updated = get_catalogo_service().update_diseno(diseno_id, dto, actor=request.auth_user)
    return JsonResponse(updated, status=200)


@require_roles("PRODUCTOR", "GESTOR_INVENTARIO", "ADMIN")
def _delete_diseno(request, diseno_id: int):
    get_catalogo_service().deactivate_diseno(diseno_id, actor=request.auth_user)
    return HttpResponse(status=204)


@require_http_methods(["GET", "PATCH", "DELETE"])
def diseno_detail_view(request, diseno_id: int):
    if request.method == "GET":
        return _get_diseno(request, diseno_id)
    if request.method == "PATCH":
        return _patch_diseno(request, diseno_id)
    return _delete_diseno(request, diseno_id)


@require_roles("PRODUCTOR", "GESTOR_INVENTARIO", "ADMIN")
def _list_consents(request, diseno_id: int):
    items = get_catalogo_service().list_consents(diseno_id, actor=request.auth_user)
    return JsonResponse({"items": items}, status=200)


@require_roles("PRODUCTOR", "GESTOR_INVENTARIO")
def _grant_consent(request, diseno_id: int):
    dto = GrantConsentDTO.from_dict(_parse_json_body(request))
    created = get_catalogo_service().grant_consent(diseno_id, dto, actor=request.auth_user)
    return JsonResponse(created, status=201)


@require_http_methods(["GET", "POST"])
def consentimientos_collection_view(request, diseno_id: int):
    if request.method == "GET":
        return _list_consents(request, diseno_id)
    return _grant_consent(request, diseno_id)


@require_http_methods(["DELETE"])
@require_roles("PRODUCTOR", "GESTOR_INVENTARIO")
def consentimiento_detail_view(request, diseno_id: int, consentimiento_id: int):
    get_catalogo_service().revoke_consent(diseno_id, consentimiento_id, actor=request.auth_user)
    return HttpResponse(status=204)
@require_GET
def categorias_collection_view(_request):
    items = get_catalogo_service().list_categorias()
    return JsonResponse({"items": items}, status=200)


@require_http_methods(["PATCH"])
@require_roles("ADMIN", "CAJERA")
def categoria_detail_view(request, categoria_id: int):
    dto = UpdateCategoriaPrecioDTO.from_dict(_parse_json_body(request))
    updated = get_catalogo_service().update_categoria_precio(categoria_id, dto)
    return JsonResponse(updated, status=200)