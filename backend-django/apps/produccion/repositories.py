from datetime import date
from typing import Optional

from django.db import connection
from django.db.models import F

from apps.catalogo.models import CategoriaProducto, Diseno
from apps.produccion.dtos import (
    FeriaRefDTO,
    LoteImpresionFilterDTO,
    PedidoProveedorFilterDTO,
)
from apps.produccion.models import LoteImpresion, PedidoProveedor
from common.pagination import PaginationParams


class ProduccionRepository:
    def get_feria_ref(self, feria_id: int) -> Optional[FeriaRefDTO]:
        """Lectura controlada de ops.ferias (esquema de Flask) sin FK física cíclica."""
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, nombre, fecha_inicio, fecha_fin, estado FROM ops.ferias WHERE id = %s",
                [feria_id],
            )
            row = cursor.fetchone()
        if not row:
            return None
        return FeriaRefDTO(
            id=row[0],
            nombre=row[1],
            fecha_inicio=row[2],
            fecha_fin=row[3],
            estado=row[4],
        )

    def get_categoria_by_id(self, categoria_id: int) -> Optional[CategoriaProducto]:
        return CategoriaProducto.objects.filter(id=categoria_id).first()

    def get_diseno_for_update(self, diseno_id: int) -> Optional[Diseno]:
        return (
            Diseno.objects.select_for_update()
            .select_related("categoria")
            .filter(id=diseno_id, activo=True)
            .first()
        )

    def create_pedido_proveedor(
        self,
        *,
        feria_id: int,
        categoria: CategoriaProducto,
        productor_id: int,
        cantidad: int,
        fecha_pedido: date,
    ) -> PedidoProveedor:
        pedido = PedidoProveedor.objects.create(
            feria_id=feria_id,
            categoria=categoria,
            productor_id=productor_id,
            cantidad=cantidad,
            fecha_pedido=fecha_pedido,
            estado=PedidoProveedor.Estado.SOLICITADO,
        )
        return (
            PedidoProveedor.objects.select_related("categoria", "productor")
            .get(id=pedido.id)
        )

    def list_pedidos_proveedor(
        self,
        filters: PedidoProveedorFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[PedidoProveedor], int]:
        qs = PedidoProveedor.objects.select_related("categoria", "productor")

        if filters.feria_id is not None:
            qs = qs.filter(feria_id=filters.feria_id)
        if filters.categoria_id is not None:
            qs = qs.filter(categoria_id=filters.categoria_id)
        if filters.estado is not None:
            qs = qs.filter(estado=filters.estado)

        total = qs.count()
        items = list(
            qs.order_by(pagination.orm_order_by, "-id")[
                pagination.offset : pagination.offset + pagination.page_size
            ]
        )
        return items, total

    def create_lote_impresion(
        self,
        *,
        diseno: Diseno,
        productor_id: int,
        cantidad: int,
        fecha_lote: date,
    ) -> LoteImpresion:
        lote = LoteImpresion.objects.create(
            diseno=diseno,
            productor_id=productor_id,
            cantidad=cantidad,
            fecha_lote=fecha_lote,
        )
        return LoteImpresion.objects.select_related("diseno", "productor").get(id=lote.id)

    def save_diseno_stock(self, diseno: Diseno) -> Diseno:
        diseno.save(update_fields=["stock_actual"])
        return diseno

    def list_lotes_impresion(
        self,
        filters: LoteImpresionFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[LoteImpresion], int]:
        qs = LoteImpresion.objects.select_related("diseno", "productor")

        if filters.diseno_id is not None:
            qs = qs.filter(diseno_id=filters.diseno_id)
        if filters.desde is not None:
            qs = qs.filter(fecha_lote__gte=filters.desde)
        if filters.hasta is not None:
            qs = qs.filter(fecha_lote__lte=filters.hasta)

        total = qs.count()
        items = list(
            qs.order_by(pagination.orm_order_by, "-id")[
                pagination.offset : pagination.offset + pagination.page_size
            ]
        )
        return items, total

    def list_alertas_stock(
        self,
        *,
        categoria_id: Optional[int],
        tipo_demanda: Optional[str],
        pagination: PaginationParams,
    ) -> tuple[list[Diseno], int]:
        qs = (
            Diseno.objects.select_related("categoria")
            .filter(activo=True, stock_actual__lt=F("stock_minimo"))
            .annotate(deficit=F("stock_minimo") - F("stock_actual"))
        )

        if categoria_id is not None:
            qs = qs.filter(categoria_id=categoria_id)
        if tipo_demanda is not None:
            qs = qs.filter(tipo_demanda=tipo_demanda)

        total = qs.count()
        items = list(
            qs.order_by(pagination.orm_order_by, "-id")[
                pagination.offset : pagination.offset + pagination.page_size
            ]
        )
        return items, total