from flask import Blueprint, g, jsonify, request

from app.common.auth import requires_auth
from app.common.pagination import parse_pagination
from app.dtos.reserva_dto import ReservaFilterDTO
from app.routes.reservas import ALLOWED_RESERVA_SORTS, get_reserva_service
from app.routes.ventas import ALLOWED_VENTA_SORTS, get_venta_service

cliente_bp = Blueprint("cliente", __name__, url_prefix="/api")


@cliente_bp.get("/mis-reservas")
@requires_auth("CLIENTE")
def list_mis_reservas():
    filters = ReservaFilterDTO.from_query(request.args)
    pagination = parse_pagination(
        request.args,
        allowed_sorts=ALLOWED_RESERVA_SORTS,
        default_sort="creado_en",
        default_order="desc",
    )
    return jsonify(get_reserva_service().list_mis_reservas(g.auth_user, filters, pagination)), 200


@cliente_bp.get("/mis-reservas/<int:reserva_id>")
@requires_auth("CLIENTE")
def get_mi_reserva(reserva_id: int):
    return jsonify(get_reserva_service().get_mi_reserva(reserva_id, actor=g.auth_user)), 200


@cliente_bp.get("/mis-comprobantes")
@requires_auth("CLIENTE")
def list_mis_comprobantes():
    pagination = parse_pagination(
        request.args,
        allowed_sorts=ALLOWED_VENTA_SORTS,
        default_sort="creado_en",
        default_order="desc",
    )
    return jsonify(get_venta_service().list_mis_comprobantes(g.auth_user, pagination)), 200


@cliente_bp.get("/mis-comprobantes/<int:venta_id>")
@requires_auth("CLIENTE")
def get_mi_comprobante(venta_id: int):
    return jsonify(get_venta_service().get_mi_comprobante(venta_id, actor=g.auth_user)), 200