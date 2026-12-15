from flask import Blueprint, g, jsonify, request

from app.common.auth import requires_auth
from app.common.errors import ValidationError
from app.common.pagination import parse_pagination
from app.dtos.finanzas_dto import (
    CreateCierreCajaDTO,
    CreateGastoDTO,
    GastoFilterDTO,
    LiquidarFeriaDTO,
)
from app.services.finanzas_service import FinanzasService

finanzas_bp = Blueprint("finanzas", __name__, url_prefix="/api")

ALLOWED_GASTO_SORTS = ("id", "monto", "tipo_gasto_id", "registrado_en")


def get_finanzas_service() -> FinanzasService:
    return FinanzasService()


def _parse_json_body(allow_empty: bool = False) -> dict:
    if allow_empty and not request.data:
        return {}
    data = request.get_json(silent=False)
    if not isinstance(data, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return data


@finanzas_bp.get("/tipos-gasto")
@requires_auth("CAJERA", "ADMIN")
def list_tipos_gasto():
    return jsonify({"items": get_finanzas_service().list_tipos_gasto()}), 200


@finanzas_bp.get("/ferias/<int:feria_id>/gastos")
@requires_auth("CAJERA", "ADMIN")
def list_gastos(feria_id: int):
    filters = GastoFilterDTO.from_query(request.args)
    pagination = parse_pagination(
        request.args,
        allowed_sorts=ALLOWED_GASTO_SORTS,
        default_sort="registrado_en",
        default_order="desc",
    )
    return jsonify(get_finanzas_service().list_gastos(feria_id, filters, pagination)), 200


@finanzas_bp.post("/ferias/<int:feria_id>/gastos")
@requires_auth("CAJERA")
def create_gasto(feria_id: int):
    dto = CreateGastoDTO.from_dict(_parse_json_body())
    created = get_finanzas_service().create_gasto(feria_id, dto, actor=g.auth_user)
    return jsonify(created), 201


@finanzas_bp.post("/ferias/<int:feria_id>/liquidar")
@requires_auth("CAJERA")
def liquidar_feria(feria_id: int):
    dto = LiquidarFeriaDTO.from_dict(_parse_json_body(allow_empty=True))
    result = get_finanzas_service().liquidar_feria(feria_id, dto, actor=g.auth_user)
    return jsonify(result), 200


@finanzas_bp.get("/ferias/<int:feria_id>/liquidacion")
@requires_auth("CAJERA", "ADMIN")
def get_liquidacion(feria_id: int):
    return jsonify(get_finanzas_service().get_liquidacion(feria_id)), 200


@finanzas_bp.post("/ferias/<int:feria_id>/cierres-caja")
@requires_auth("CAJERA")
def create_cierre_caja(feria_id: int):
    dto = CreateCierreCajaDTO.from_dict(_parse_json_body())
    created = get_finanzas_service().registrar_cierre_caja(feria_id, dto, actor=g.auth_user)
    return jsonify(created), 201