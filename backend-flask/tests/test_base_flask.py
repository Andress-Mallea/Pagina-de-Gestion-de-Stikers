from datetime import date, datetime, timezone
from decimal import Decimal
from app import create_app
import pytest

from app.common.errors import BusinessRuleError, ForbiddenError, ValidationError
from app.common.pagination import parse_pagination
from app.models import Feria
from app.rules_config import (
    FERIA_TRANSICIONES_VALIDAS,
    MARGEN_MINIMO_RENTABILIDAD,
    PROMO_BLOQUE_CANTIDAD,
    PROMO_BLOQUE_PRECIO_BS,
    RESERVA_IMPAGA_TTL_MINUTOS,
)


def test_health_check_opera_sobre_esquema_ops(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.get_json() == {
        "status": "ok",
        "service": "flask",
        "schema": "ops",
    }


def test_creacion_feria_en_esquema_ops(db_session):
    feria = Feria(
        nombre="Feria Arte Santa Cruz",
        ciudad="Santa Cruz de la Sierra",
        fecha_inicio=date(2026, 12, 20),
        fecha_fin=date(2026, 12, 21),
        cierre_dia_1=datetime(2026, 12, 20, 22, 0, tzinfo=timezone.utc),
        estado="POSTULADA",
    )
    db_session.add(feria)
    db_session.flush()
    assert feria.id is not None
    assert feria.estado == "POSTULADA"


def test_manejador_centralizado_devuelve_formato_reglas_md():
    test_app = create_app({"TESTING": True})

    @test_app.get("/api/_test_422")
    def _raise_422():
        raise BusinessRuleError(
            mensaje="Transición inválida.",
            codigo="TRANSICION_FERIA_INVALIDA",
            campo="estado",
        )

    @test_app.get("/api/_test_403")
    def _raise_403():
        raise ForbiddenError(
            mensaje="No puedes ver comprobantes ajenos.",
            codigo="ACCESO_PRIVADO_DENEGADO",
        )

    test_client = test_app.test_client()

    resp_422 = test_client.get("/api/_test_422")
    assert resp_422.status_code == 422
    assert resp_422.get_json() == {
        "error": {
            "codigo": "TRANSICION_FERIA_INVALIDA",
            "mensaje": "Transición inválida.",
            "campo": "estado",
        }
    }

    resp_403 = test_client.get("/api/_test_403")
    assert resp_403.status_code == 403
    assert resp_403.get_json()["error"]["codigo"] == "ACCESO_PRIVADO_DENEGADO"

def test_parse_pagination_valida_limites_y_orden():
    params = parse_pagination(
        {"page": "3", "page_size": "25", "sort": "fecha_inicio", "order": "asc"},
        ["fecha_inicio", "id"],
    )
    assert params.offset == 50
    assert params.sort == "fecha_inicio"

    with pytest.raises(ValidationError):
        parse_pagination({"page_size": "500"}, ["id"])

    with pytest.raises(ValidationError):
        parse_pagination({"sort": "sql_injection"}, ["id"])


def test_parametros_reglas_flask_centralizados():
    assert FERIA_TRANSICIONES_VALIDAS["POSTULADA"] == "CONFIRMADA"
    assert PROMO_BLOQUE_CANTIDAD == 5
    assert PROMO_BLOQUE_PRECIO_BS == Decimal("15.00")
    assert MARGEN_MINIMO_RENTABILIDAD == Decimal("0.20")
    assert RESERVA_IMPAGA_TTL_MINUTOS == 90