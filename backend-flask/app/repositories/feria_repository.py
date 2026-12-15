from typing import Optional
from decimal import Decimal
from sqlalchemy import func, or_, select

from app.common.pagination import PaginationParams
from app.dtos.feria_dto import FeriaFilterDTO
from app.extensions import db
from app.models import CierreCaja, Feria, Venta

SORT_COLUMNS = {
    "id": Feria.id,
    "nombre": Feria.nombre,
    "ciudad": Feria.ciudad,
    "fecha_inicio": Feria.fecha_inicio,
    "fecha_fin": Feria.fecha_fin,
    "estado": Feria.estado,
    "creado_en": Feria.creado_en,
}


class FeriaRepository:
    def get_by_id(self, feria_id: int) -> Optional[Feria]:
        return db.session.get(Feria, feria_id)

    def list_paginated(
        self,
        filters: FeriaFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[Feria], int]:
        stmt = select(Feria)
        count_stmt = select(func.count(Feria.id))

        conditions = []
        if filters.estado:
            conditions.append(Feria.estado == filters.estado)
        if filters.ciudad:
            conditions.append(Feria.ciudad.ilike(f"%{filters.ciudad}%"))
        if filters.desde:
            conditions.append(Feria.fecha_inicio >= filters.desde)
        if filters.hasta:
            conditions.append(Feria.fecha_inicio <= filters.hasta)
        if filters.q:
            pattern = f"%{filters.q}%"
            conditions.append(or_(Feria.nombre.ilike(pattern), Feria.ciudad.ilike(pattern)))

        if conditions:
            stmt = stmt.where(*conditions)
            count_stmt = count_stmt.where(*conditions)

        total = db.session.execute(count_stmt).scalar_one()

        sort_col = SORT_COLUMNS[pagination.sort]
        order_expr = sort_col.desc() if pagination.order == "desc" else sort_col.asc()
        stmt = (
            stmt.order_by(order_expr, Feria.id.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        items = list(db.session.scalars(stmt).all())
        return items, total

    def add(self, feria: Feria) -> Feria:
        db.session.add(feria)
        return feria

    def commit(self) -> None:
        db.session.commit()
    def list_disponibles_para_reserva(
        self,
        *,
        q: str,
        estados_permitidos: frozenset[str],
        pagination: PaginationParams,
    ) -> tuple[list[Feria], int]:
        conditions = [Feria.estado.in_(tuple(estados_permitidos))]
        if q:
            pattern = f"%{q}%"
            conditions.append(or_(Feria.nombre.ilike(pattern), Feria.ciudad.ilike(pattern)))

        count_stmt = select(func.count(Feria.id)).where(*conditions)
        total = db.session.execute(count_stmt).scalar_one()

        stmt = (
            select(Feria)
            .where(*conditions)
            .order_by(Feria.fecha_inicio.asc(), Feria.id.asc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        items = list(db.session.scalars(stmt).all())
        return items, total
    def sum_ventas_activas_feria(self, feria_id: int) -> Decimal:
        stmt = select(func.coalesce(func.sum(Venta.total), 0)).where(
            Venta.feria_id == feria_id,
            Venta.estado.in_(("ACTIVA", "CAMBIADA")),
        )
        return Decimal(str(db.session.execute(stmt).scalar_one())).quantize(Decimal("0.01"))

    def get_ultimo_cierre_caja(self, feria_id: int) -> Optional[CierreCaja]:
        stmt = (
            select(CierreCaja)
            .where(CierreCaja.feria_id == feria_id)
            .order_by(CierreCaja.id.desc())
            .limit(1)
        )
        return db.session.scalars(stmt).first()