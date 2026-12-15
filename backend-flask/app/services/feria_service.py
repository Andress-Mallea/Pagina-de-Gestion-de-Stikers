from app.common.errors import BusinessRuleError, NotFoundError
from app.common.pagination import PaginationParams, build_paginated_response
from app.dtos.feria_dto import (
    ChangeFeriaEstadoDTO,
    CreateFeriaDTO,
    FeriaFilterDTO,
    serialize_feria,
    serialize_feria_disponible
    
)
from app.rules_config import FERIA_ESTADOS_PERMITE_RESERVA
from app.models import Feria
from app.repositories.feria_repository import FeriaRepository
from app.services.feria_state import RN03_MENSAJE, FeriaStateMachine


class FeriaService:
    """Casos de uso de ferias y ciclo de vida RN-03 (sin dependencias HTTP)."""

    def __init__(self, repo: FeriaRepository | None = None) -> None:
        self.repo = repo or FeriaRepository()

    def list_ferias(self, filters: FeriaFilterDTO, pagination: PaginationParams) -> dict:
        items, total = self.repo.list_paginated(filters, pagination)
        return build_paginated_response(items, total, pagination, serialize_feria)

    def get_feria(self, feria_id: int) -> dict:
        feria = self.repo.get_by_id(feria_id)
        if not feria:
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA", "feria_id")
        total_ventas_activas = self.repo.sum_ventas_activas_feria(feria.id)
        ultimo_cierre = self.repo.get_ultimo_cierre_caja(feria.id)
        return serialize_feria(
            feria,
            total_ventas_activas=total_ventas_activas,
            ultimo_cierre=ultimo_cierre,
            include_resumen_caja=True,
        )
    def create_feria(self, dto: CreateFeriaDTO) -> dict:
        feria = Feria(
            nombre=dto.nombre,
            ciudad=dto.ciudad,
            fecha_inicio=dto.fecha_inicio,
            fecha_fin=dto.fecha_fin,
            cierre_dia_1=dto.cierre_dia_1,
            estado="POSTULADA",
        )
        self.repo.add(feria)
        self.repo.commit()
        return serialize_feria(feria)

    def change_estado(
        self,
        feria_id: int,
        dto: ChangeFeriaEstadoDTO,
        *,
        allow_liquidada_direct: bool = False,
    ) -> dict:
        feria = self.repo.get_by_id(feria_id)
        if not feria:
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA")

        if dto.estado == "LIQUIDADA" and not allow_liquidada_direct:
            raise BusinessRuleError(
                mensaje=RN03_MENSAJE,
                codigo="TRANSICION_FERIA_INVALIDA",
                campo="estado",
            )

        FeriaStateMachine.validate_transition(feria.estado, dto.estado)
        feria.estado = dto.estado
        self.repo.commit()
        return serialize_feria(feria)
    def listar_disponibles_para_reserva(
        self,
        *,
        q: str,
        pagination: PaginationParams,
    ) -> dict:
        items, total = self.repo.list_disponibles_para_reserva(
            q=q,
            estados_permitidos=FERIA_ESTADOS_PERMITE_RESERVA,
            pagination=pagination,
        )
        return build_paginated_response(items, total, pagination, serialize_feria_disponible)