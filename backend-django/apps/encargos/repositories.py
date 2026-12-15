from typing import Optional

from apps.catalogo.models import Diseno
from apps.encargos.dtos import EncargoFilterDTO
from apps.encargos.models import Encargo
from common.pagination import PaginationParams


class EncargoRepository:
    def get_diseno_activo(self, diseno_id: int) -> Optional[Diseno]:
        return Diseno.objects.filter(id=diseno_id, activo=True).first()

    def get_diseno_for_update(self, diseno_id: int) -> Optional[Diseno]:
        return Diseno.objects.select_for_update().filter(id=diseno_id, activo=True).first()

    def save_diseno_stock(self, diseno: Diseno) -> Diseno:
        diseno.save(update_fields=["stock_actual", "stock_reservado"])
        return diseno

    def get_encargo_by_id(self, encargo_id: int) -> Optional[Encargo]:
        return (
            Encargo.objects.select_related("cliente", "productor", "diseno_reservado")
            .filter(id=encargo_id)
            .first()
        )

    def create_encargo(
        self,
        *,
        cliente_id: int,
        descripcion: str,
        etiqueta_contenido: str,
        diseno_reservado: Optional[Diseno],
    ) -> Encargo:
        encargo = Encargo.objects.create(
            cliente_id=cliente_id,
            descripcion=descripcion,
            etiqueta_contenido=etiqueta_contenido,
            estado=Encargo.Estado.PENDIENTE,
            diseno_reservado=diseno_reservado,
        )
        return self.get_encargo_by_id(encargo.id)

    def save_encargo(self, encargo: Encargo) -> Encargo:
        encargo.save(update_fields=["estado", "productor"])
        return self.get_encargo_by_id(encargo.id)

    def list_encargos(
        self,
        filters: EncargoFilterDTO,
        pagination: PaginationParams,
        *,
        cliente_id: Optional[int] = None,
    ) -> tuple[list[Encargo], int]:
        qs = Encargo.objects.select_related("cliente", "productor", "diseno_reservado")

        if cliente_id is not None:
            qs = qs.filter(cliente_id=cliente_id)
        if filters.estado is not None:
            qs = qs.filter(estado=filters.estado)
        if filters.etiqueta_contenido is not None:
            qs = qs.filter(etiqueta_contenido=filters.etiqueta_contenido)

        total = qs.count()
        items = list(
            qs.order_by(pagination.orm_order_by, "-id")[
                pagination.offset : pagination.offset + pagination.page_size
            ]
        )
        return items, total