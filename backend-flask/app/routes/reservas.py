from flask import Blueprint, current_app, g, jsonify, request

from app.common.auth import requires_auth
from app.common.django_client import DjangoInventoryClient
from app.common.errors import ValidationError
from app.common.pagination import parse_pagination
from app.dtos.reserva_dto import CreateReservaDTO, ReservaFilterDTO
from app.services.reserva_service import ReservaService

reservas_bp = Blueprint("reservas", __name__, url_prefix="/api")

ALLOWED_RESERVA_SORTS = ("id", "estado", "tipo_pago", "expira_en", "creado_en")


def get_reserva_service() -> ReservaService:
    inv_client = DjangoInventoryClient(
        base_url=current_app.config["DJANGO_INTERNAL_URL"],
        internal_secret=current_app.config["INTERNAL_API_SECRET"],
    )
    return ReservaService(inventory_client=inv_client)


def _parse_json_body() -> dict:
    data = request.get_json(silent=False)
    if not isinstance(data, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return data


@reservas_bp.get("/ferias/<int:feria_id>/reservas")
@requires_auth("GESTOR_INVENTARIO", "CAJERA", "ADMIN")
def list_reservas_feria(feria_id: int):
    filters = ReservaFilterDTO.from_query(request.args)
    pagination = parse_pagination(
        request.args,
        allowed_sorts=ALLOWED_RESERVA_SORTS,
        default_sort="creado_en",
        default_order="desc",
    )
    return jsonify(get_reserva_service().list_reservas_feria(feria_id, filters, pagination)), 200


@reservas_bp.post("/ferias/<int:feria_id>/reservas")
@requires_auth("CLIENTE", "GESTOR_INVENTARIO")
def create_reserva(feria_id: int):
    dto = CreateReservaDTO.from_dict(_parse_json_body())
    created = get_reserva_service().create_reserva(feria_id, dto, actor=g.auth_user)
    return jsonify(created), 201


@reservas_bp.post("/reservas/liberar-expiradas")
@requires_auth("GESTOR_INVENTARIO", "ADMIN")
def liberar_reservas_expiradas():
    result = get_reserva_service().liberar_expiradas()
    return jsonify(result), 200


@reservas_bp.patch("/reservas/<int:reserva_id>/entregar")
@requires_auth("GESTOR_INVENTARIO", "CAJERA")
def entregar_reserva(reserva_id: int):
    return jsonify(get_reserva_service().entregar_reserva(reserva_id)), 200


@reservas_bp.patch("/reservas/<int:reserva_id>/cancelar")
@requires_auth("CLIENTE", "GESTOR_INVENTARIO")
def cancelar_reserva(reserva_id: int):
    return jsonify(get_reserva_service().cancelar_reserva(reserva_id, actor=g.auth_user)), 200