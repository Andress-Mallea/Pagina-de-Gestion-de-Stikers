from decimal import Decimal
from typing import Optional

from sqlalchemy import func, select

from app.common.pagination import PaginationParams
from app.dtos.venta_dto import CategoriaRefDTO, VentaFilterDTO
from app.extensions import db
from app.models import Feria, Venta, core_categorias_producto, core_usuarios

VENTA_SORT_COLUMNS = {
    "id": Venta.id,
    "total": Venta.total,
    "estado": Venta.estado,
    "creado_en": Venta.creado_en,
}


class VentaRepository:
    def get_feria_by_id(self, feria_id: int) -> Optional[Feria]:
        return db.session.get(Feria, feria_id)

    def usuario_exists(self, user_id: int) -> bool:
        stmt = select(core_usuarios.c.id).where(core_usuarios.c.id == user_id)
        return db.session.execute(stmt).scalar_one_or_none() is not None

    def get_categorias_by_ids(self, categoria_ids: set[int]) -> dict[int, CategoriaRefDTO]:
        if not categoria_ids:
            return {}
        stmt = select(
            core_categorias_producto.c.id,
            core_categorias_producto.c.codigo,
            core_categorias_producto.c.nombre,
            core_categorias_producto.c.precio_unitario,
            core_categorias_producto.c.aplica_promo_5x15,
        ).where(core_categorias_producto.c.id.in_(categoria_ids))
        rows = db.session.execute(stmt).all()
        return {
            row.id: CategoriaRefDTO(
                id=row.id,
                codigo=row.codigo,
                nombre=row.nombre,
                precio_unitario=Decimal(str(row.precio_unitario)).quantize(Decimal("0.01")),
                aplica_promo_5x15=bool(row.aplica_promo_5x15),
            )
            for row in rows
        }

    def get_venta_with_feria(self, venta_id: int) -> Optional[tuple[Venta, Feria]]:
        stmt = (
            select(Venta, Feria)
            .join(Feria, Venta.feria_id == Feria.id)
            .where(Venta.id == venta_id)
        )
        row = db.session.execute(stmt).first()
        return (row[0], row[1]) if row else None

    def list_ventas_paginated(
        self,
        feria_id: int,
        filters: VentaFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[Venta], int]:
        conditions = [Venta.feria_id == feria_id]
        if filters.estado:
            conditions.append(Venta.estado == filters.estado)
        if filters.cajero_id is not None:
            conditions.append(Venta.cajero_id == filters.cajero_id)

        count_stmt = select(func.count(Venta.id)).where(*conditions)
        total = db.session.execute(count_stmt).scalar_one()

        sort_col = VENTA_SORT_COLUMNS[pagination.sort]
        order_expr = sort_col.desc() if pagination.order == "desc" else sort_col.asc()

        stmt = (
            select(Venta)
            .where(*conditions)
            .order_by(order_expr, Venta.id.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        items = list(db.session.scalars(stmt).all())
        return items, total

    def add(self, venta: Venta) -> None:
        db.session.add(venta)

    def commit(self) -> None:
        db.session.commit()

    def rollback(self) -> None:
        db.session.rollback()
    def list_comprobantes_by_cliente(
        self,
        cliente_id: int,
        pagination: PaginationParams,
    ) -> tuple[list[tuple[Venta, Feria]], int]:
        count_stmt = select(func.count(Venta.id)).where(Venta.cliente_id == cliente_id)
        total = db.session.execute(count_stmt).scalar_one()

        sort_col = VENTA_SORT_COLUMNS[pagination.sort]
        order_expr = sort_col.desc() if pagination.order == "desc" else sort_col.asc()

        stmt = (
            select(Venta, Feria)
            .join(Feria, Venta.feria_id == Feria.id)
            .where(Venta.cliente_id == cliente_id)
            .order_by(order_expr, Venta.id.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        rows = list(db.session.execute(stmt).all())
        return [(r[0], r[1]) for r in rows], total