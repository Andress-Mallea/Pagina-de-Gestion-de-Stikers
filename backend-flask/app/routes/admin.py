from flask import Blueprint, jsonify, request

from app.common.auth import requires_auth
from app.common.pagination import parse_pagination
from app.dtos.admin_dto import (
    AuditoriaAnulacionFilterDTO,
    AuditoriaCajaFilterDTO,
    RentabilidadFilterDTO,
)
from app.services.admin_service import AdminService

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")

ALLOWED_RENTABILIDAD_SORTS = (
    "id",
    "fecha_inicio",
    "total_ventas",
    "total_gastos",
    "ganancia_neta",
    "porcentaje_margen",
    "fondo_comun",
    "liquidada_en",
)
ALLOWED_CIERRE_SORTS = (
    "id",
    "declarado_en",
    "diferencia",
    "efectivo_contado",
    "ventas_registradas_snapshot",
)
ALLOWED_ANULACION_SORTS = ("id", "creado_en", "total", "estado")


def get_admin_service() -> AdminService:
    return AdminService()


@admin_bp.get("/rentabilidad-ferias")
@requires_auth("ADMIN")
def get_rentabilidad_ferias():
    filters = RentabilidadFilterDTO.from_query(request.args)
    pagination = parse_pagination(
        request.args,
        allowed_sorts=ALLOWED_RENTABILIDAD_SORTS,
        default_sort="fecha_inicio",
        default_order="desc",
    )
    return jsonify(get_admin_service().get_rentabilidad_ferias(filters, pagination)), 200


@admin_bp.get("/auditoria-caja")
@requires_auth("ADMIN")
def get_auditoria_caja():
    filters = AuditoriaCajaFilterDTO.from_query(request.args)
    pagination = parse_pagination(
        request.args,
        allowed_sorts=ALLOWED_CIERRE_SORTS,
        default_sort="declarado_en",
        default_order="desc",
    )
    return jsonify(get_admin_service().get_auditoria_caja(filters, pagination)), 200


@admin_bp.get("/auditoria-anulaciones")
@requires_auth("ADMIN")
def get_auditoria_anulaciones():
    filters = AuditoriaAnulacionFilterDTO.from_query(request.args)
    pagination = parse_pagination(
        request.args,
        allowed_sorts=ALLOWED_ANULACION_SORTS,
        default_sort="creado_en",
        default_order="desc",
    )
    return jsonify(get_admin_service().get_auditoria_anulaciones(filters, pagination)), 200