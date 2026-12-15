from decimal import Decimal
from typing import Optional

from django.db import connection

from apps.catalogo.models import Diseno
from apps.inventario.dtos import ConteoFilterDTO, MermaFilterDTO
from apps.inventario.models import ConteoFeria, Merma
from common.pagination import PaginationParams


class InventarioRepository:
    def feria_exists(self, feria_id: int) -> bool:
        """Verifica existencia de feria en ops.ferias (solo lectura)."""
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM ops.ferias WHERE id = %s", [feria_id])
            return cursor.fetchone() is not None

    def get_diseno_by_id(self, diseno_id: int) -> Optional[Diseno]:
        return Diseno.objects.select_related("categoria").filter(id=diseno_id, activo=True).first()

    def get_diseno_for_update(self, diseno_id: int) -> Optional[Diseno]:
        return (
            Diseno.objects.select_for_update()
            .select_related("categoria")
            .filter(id=diseno_id, activo=True)
            .first()
        )

    def save_diseno_stock(self, diseno: Diseno) -> Diseno:
        diseno.save(update_fields=["stock_actual", "stock_reservado"])
        return diseno

    def get_conteo_by_feria_and_diseno(self, feria_id: int, diseno_id: int) -> Optional[ConteoFeria]:
        return (
            ConteoFeria.objects.select_related("diseno", "diseno__categoria", "gestor")
            .filter(feria_id=feria_id, diseno_id=diseno_id)
            .first()
        )

    def get_conteo_by_id(self, feria_id: int, conteo_id: int) -> Optional[ConteoFeria]:
        return (
            ConteoFeria.objects.select_related("diseno", "diseno__categoria", "gestor")
            .filter(id=conteo_id, feria_id=feria_id)
            .first()
        )

    def create_conteo(
        self,
        *,
        feria_id: int,
        diseno: Diseno,
        gestor_id: int,
        cantidad_inicial: int,
        reimpresiones_intermedias: int,
        cantidad_final: Optional[int],
    ) -> ConteoFeria:
        conteo = ConteoFeria.objects.create(
            feria_id=feria_id,
            diseno=diseno,
            gestor_id=gestor_id,
            cantidad_inicial=cantidad_inicial,
            reimpresiones_intermedias=reimpresiones_intermedias,
            cantidad_final=cantidad_final,
        )
        return self.get_conteo_by_id(feria_id, conteo.id)

    def save_conteo(self, conteo: ConteoFeria) -> ConteoFeria:
        conteo.save(update_fields=["reimpresiones_intermedias", "cantidad_final"])
        return self.get_conteo_by_id(conteo.feria_id, conteo.id)

    def list_conteos(
        self,
        feria_id: int,
        filters: ConteoFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[ConteoFeria], int]:
        qs = ConteoFeria.objects.select_related("diseno", "diseno__categoria", "gestor").filter(
            feria_id=feria_id
        )

        if filters.diseno_id is not None:
            qs = qs.filter(diseno_id=filters.diseno_id)
        if filters.solo_pendientes is True:
            qs = qs.filter(cantidad_final__isnull=True)
        elif filters.solo_pendientes is False:
            qs = qs.filter(cantidad_final__isnull=False)

        total = qs.count()
        items = list(
            qs.order_by(pagination.orm_order_by, "-id")[
                pagination.offset : pagination.offset + pagination.page_size
            ]
        )
        return items, total

    def create_merma(
        self,
        *,
        diseno: Diseno,
        gestor_id: int,
        cantidad: int,
        tipo_resolucion: str,
        descuento_porcentaje: Optional[Decimal],
        precio_liquidacion: Decimal,
    ) -> Merma:
        merma = Merma.objects.create(
            diseno=diseno,
            gestor_id=gestor_id,
            cantidad=cantidad,
            tipo_resolucion=tipo_resolucion,
            descuento_porcentaje=descuento_porcentaje,
            precio_liquidacion=precio_liquidacion,
        )
        return Merma.objects.select_related("diseno", "diseno__categoria", "gestor").get(id=merma.id)

    def list_mermas(
        self,
        filters: MermaFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[Merma], int]:
        qs = Merma.objects.select_related("diseno", "diseno__categoria", "gestor")

        if filters.categoria_id is not None:
            qs = qs.filter(diseno__categoria_id=filters.categoria_id)
        if filters.tipo_resolucion is not None:
            qs = qs.filter(tipo_resolucion=filters.tipo_resolucion)

        total = qs.count()
        items = list(
            qs.order_by(pagination.orm_order_by, "-id")[
                pagination.offset : pagination.offset + pagination.page_size
            ]
        )
        return items, total