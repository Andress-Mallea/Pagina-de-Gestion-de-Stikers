from flask import Blueprint, g, jsonify, request

from app.common.auth import requires_auth
from app.common.errors import GoneError
from app.common.pagination import parse_pagination
from app.routes.ventas import ALLOWED_VENTA_SORTS, get_venta_service

MENSAJE_RESERVAS_RETIRADAS = (
    "La funcionalidad de reservas (RN-10) fue retirada del sistema por decisión de negocio."
)

cliente_bp = Blueprint("cliente", __name__, url_prefix="/api")


@cliente_bp.get("/mis-reservas")
def mis_reservas_retiradas():
    raise GoneError(mensaje=MENSAJE_RESERVAS_RETIRADAS, codigo="FUNCIONALIDAD_RETIRADA")


@cliente_bp.get("/mis-reservas/<int:reserva_id>")
def mi_reserva_detalle_retirada(reserva_id: int):
    raise GoneError(mensaje=MENSAJE_RESERVAS_RETIRADAS, codigo="FUNCIONALIDAD_RETIRADA")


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