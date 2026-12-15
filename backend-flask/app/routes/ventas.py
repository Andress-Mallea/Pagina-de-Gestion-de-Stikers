from flask import Blueprint, current_app, g, jsonify, request

from app.common.auth import requires_auth
from app.common.django_client import DjangoInventoryClient
from app.common.errors import ValidationError
from app.common.pagination import parse_pagination
from app.dtos.venta_dto import AnularVentaDTO, CreateVentaDTO, VentaFilterDTO
from app.services.venta_service import VentaService

ventas_bp = Blueprint("ventas", __name__, url_prefix="/api")

ALLOWED_VENTA_SORTS = ("id", "total", "estado", "creado_en")


def get_venta_service() -> VentaService:
    inv_client = DjangoInventoryClient(
        base_url=current_app.config["DJANGO_INTERNAL_URL"],
        internal_secret=current_app.config["INTERNAL_API_SECRET"],
    )
    return VentaService(inventory_client=inv_client)


def _parse_json_body() -> dict:
    data = request.get_json(silent=False)
    if not isinstance(data, dict):
        raise ValidationError("El cuerpo JSON debe ser un objeto.", "JSON_INVALIDO")
    return data


@ventas_bp.get("/ferias/<int:feria_id>/ventas")
@requires_auth("CAJERA", "ADMIN")
def list_ventas(feria_id: int):
    filters = VentaFilterDTO.from_query(request.args)
    pagination = parse_pagination(
        request.args,
        allowed_sorts=ALLOWED_VENTA_SORTS,
        default_sort="creado_en",
        default_order="desc",
    )
    return jsonify(get_venta_service().list_ventas(feria_id, filters, pagination)), 200


@ventas_bp.post("/ferias/<int:feria_id>/ventas")
@requires_auth("CAJERA")
def create_venta(feria_id: int):
    dto = CreateVentaDTO.from_dict(_parse_json_body())
    created = get_venta_service().create_venta(feria_id, dto, actor=g.auth_user)
    return jsonify(created), 201


@ventas_bp.post("/ventas/<int:venta_id>/anular")
@requires_auth("CAJERA")
def anular_venta(venta_id: int):
    dto = AnularVentaDTO.from_dict(_parse_json_body())
    updated = get_venta_service().anular_o_cambiar_venta(venta_id, dto, actor=g.auth_user)
    return jsonify(updated), 200