import pytest
from django.http import HttpRequest
from common.errors import BusinessRuleError, ForbiddenError, ValidationError
from common.exception_handler import DomainExceptionMiddleware
from common.pagination import parse_pagination
from common.rules_config import (
    ETIQUETAS_CONTENIDO_PROHIBIDAS,
    LOTES_LIMITES,
    PLAZO_PROVEEDOR_DIAS,
)
from apps.identidad.models import Rol


@pytest.mark.django_db
def test_health_check_opera_sobre_esquema_core(client):
    resp = client.get("/api/health/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "django"
    assert body["schema"] == "core"


@pytest.mark.django_db
def test_roles_iniciales_sembrados_en_esquema_core():
    codigos = set(Rol.objects.values_list("codigo", flat=True))
    assert codigos == {
        Rol.Codigo.PRODUCTOR,
        Rol.Codigo.CAJERA,
        Rol.Codigo.GESTOR_INVENTARIO,
        Rol.Codigo.CLIENTE,
        Rol.Codigo.ADMIN,
    }

def test_middleware_serializa_excepciones_con_contrato_reglas_md():
    middleware = DomainExceptionMiddleware(lambda req: None)
    err = BusinessRuleError(
        mensaje="Plazo vencido.",
        codigo="PLAZO_PROVEEDOR_VENCIDO",
        campo="fecha_pedido",
    )
    resp = middleware.process_exception(HttpRequest(), err)
    assert resp.status_code == 422
    assert resp.headers["Content-Type"] == "application/json"
    import json
    assert json.loads(resp.content) == {
        "error": {
            "codigo": "PLAZO_PROVEEDOR_VENCIDO",
            "mensaje": "Plazo vencido.",
            "campo": "fecha_pedido",
        }
    }

    forbidden = ForbiddenError("Sin permiso.", "AUTORIA_SIN_CONSENTIMIENTO", "autor_id")
    resp_403 = middleware.process_exception(HttpRequest(), forbidden)
    assert resp_403.status_code == 403


def test_parse_pagination_valida_limites_y_orden():
    params = parse_pagination({"page": "2", "page_size": "50", "sort": "creado_en", "order": "asc"}, ["creado_en", "id"])
    assert params.offset == 50
    assert params.orm_order_by == "creado_en"

    with pytest.raises(ValidationError):
        parse_pagination({"page_size": "999"}, ["id"])

    with pytest.raises(ValidationError):
        parse_pagination({"sort": "campo_inyectado"}, ["id"])


def test_parametros_reglas_centralizados():
    assert PLAZO_PROVEEDOR_DIAS["PIN"] == 30
    assert PLAZO_PROVEEDOR_DIAS["ARTE_GRANDE"] == 7
    assert LOTES_LIMITES["REGULAR"]["max_lote"] == 9
    assert LOTES_LIMITES["FAVORITO"]["max_lote"] == 30
    assert {"NSFW", "IMPUDICO", "VIOLENTO"}.issubset(ETIQUETAS_CONTENIDO_PROHIBIDAS)