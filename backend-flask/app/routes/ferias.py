from flask import Blueprint, jsonify, request

from app.common.auth import requires_auth
from app.common.errors import ValidationError
from app.common.pagination import parse_pagination
from app.dtos.feria_dto import ChangeFeriaEstadoDTO, CreateFeriaDTO, FeriaFilterDTO
from app.services.feria_service import FeriaService

ferias_bp = Blueprint("ferias", __name__, url_prefix="/api/ferias")

ALLOWED_FERIAS_SORTS = (
    "id",
    "nombre",
    "ciudad",
    "fecha_inicio",
    "fecha_fin",
    "estado",
    "creado_en",
)


def get_feria_service() -> FeriaService:
    return FeriaService()


def _parse_json_body() -> dict:
    data = request.get_json(silent=False)
    if not isinstance(data, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return data


@ferias_bp.get("")
@requires_auth("CAJERA", "GESTOR_INVENTARIO", "PRODUCTOR", "ADMIN")
def list_ferias():
    filters = FeriaFilterDTO.from_query(request.args)
    pagination = parse_pagination(
        request.args,
        allowed_sorts=ALLOWED_FERIAS_SORTS,
        default_sort="fecha_inicio",
        default_order="desc",
    )
    result = get_feria_service().list_ferias(filters, pagination)
    return jsonify(result), 200


@ferias_bp.post("")
@requires_auth("CAJERA", "ADMIN")
def create_feria():
    dto = CreateFeriaDTO.from_dict(_parse_json_body())
    created = get_feria_service().create_feria(dto)
    return jsonify(created), 201


@ferias_bp.get("/<int:feria_id>")
@requires_auth("CAJERA", "GESTOR_INVENTARIO", "PRODUCTOR", "ADMIN")
def get_feria(feria_id: int):
    return jsonify(get_feria_service().get_feria(feria_id)), 200


@ferias_bp.patch("/<int:feria_id>/estado")
@requires_auth("CAJERA")
def change_feria_estado(feria_id: int):
    dto = ChangeFeriaEstadoDTO.from_dict(_parse_json_body())
    updated = get_feria_service().change_estado(feria_id, dto)
    return jsonify(updated), 200
@ferias_bp.get("/disponibles")
@requires_auth("CLIENTE", "GESTOR_INVENTARIO", "CAJERA", "ADMIN")
def listar_ferias_disponibles():
    q = (request.args.get("q") or "").strip()
    pagination = parse_pagination(
        request.args,
        allowed_sorts=("fecha_inicio", "id"),
        default_sort="fecha_inicio",
        default_order="asc",
    )
    resultado = get_feria_service().listar_disponibles_para_reserva(q=q, pagination=pagination)
    return jsonify(resultado), 200