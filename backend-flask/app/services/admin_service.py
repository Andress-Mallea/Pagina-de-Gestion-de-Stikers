from app.common.pagination import PaginationParams, build_paginated_response
from app.dtos.admin_dto import (
    AuditoriaAnulacionFilterDTO,
    AuditoriaCajaFilterDTO,
    RentabilidadFilterDTO,
    serialize_auditoria_anulacion,
    serialize_auditoria_cierre,
    serialize_rentabilidad_feria,
)
from app.repositories.admin_repository import AdminRepository


class AdminService:
    """Casos de uso de administración en Flask (Vista Admin 2 y Vista Admin 3)."""

    def __init__(self, repo: AdminRepository | None = None) -> None:
        self.repo = repo or AdminRepository()

    def get_rentabilidad_ferias(
        self,
        filters: RentabilidadFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        rows, total, resumen, desglose = self.repo.list_rentabilidad_ferias(filters, pagination)
        payload = build_paginated_response(
            rows,
            total,
            pagination,
            lambda row: serialize_rentabilidad_feria(row[0], row[1]),
        )
        payload["resumen"] = resumen
        payload["desglose_gastos_por_rubro"] = desglose
        return payload

    def get_auditoria_caja(
        self,
        filters: AuditoriaCajaFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        rows, total, resumen = self.repo.list_auditoria_caja(filters, pagination)
        payload = build_paginated_response(
            rows,
            total,
            pagination,
            lambda row: serialize_auditoria_cierre(row[0], row[1], row[2], row[3]),
        )
        payload["resumen"] = resumen
        return payload

    def get_auditoria_anulaciones(
        self,
        filters: AuditoriaAnulacionFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        rows, total, resumen = self.repo.list_auditoria_anulaciones(filters, pagination)
        payload = build_paginated_response(
            rows,
            total,
            pagination,
            lambda row: serialize_auditoria_anulacion(row[0], row[1], row[2], row[3]),
        )
        payload["resumen"] = resumen
        return payload