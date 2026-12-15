from datetime import datetime
from typing import Optional

from sqlalchemy import func, select

from app.common.pagination import PaginationParams
from app.dtos.reserva_dto import ReservaFilterDTO
from app.extensions import db
from app.models import Feria, Reserva, core_disenos, core_usuarios

RESERVA_SORT_COLUMNS = {
    "id": Reserva.id,
    "estado": Reserva.estado,
    "tipo_pago": Reserva.tipo_pago,
    "expira_en": Reserva.expira_en,
    "creado_en": Reserva.creado_en,
}


class ReservaRepository:
    def get_feria_by_id(self, feria_id: int) -> Optional[Feria]:
        return db.session.get(Feria, feria_id)

    def get_diseno_titulo(self, diseno_id: int) -> Optional[str]:
        stmt = select(core_disenos.c.titulo).where(core_disenos.c.id == diseno_id)
        return db.session.execute(stmt).scalar_one_or_none()

    def usuario_exists(self, user_id: int) -> bool:
        stmt = select(core_usuarios.c.id).where(core_usuarios.c.id == user_id)
        return db.session.execute(stmt).scalar_one_or_none() is not None

    def get_reserva_detail(self, reserva_id: int) -> Optional[tuple[Reserva, Feria, str]]:
        stmt = (
            select(Reserva, Feria, core_disenos.c.titulo)
            .join(Feria, Reserva.feria_id == Feria.id)
            .join(core_disenos, Reserva.diseno_id == core_disenos.c.id)
            .where(Reserva.id == reserva_id)
        )
        row = db.session.execute(stmt).first()
        return (row[0], row[1], row[2]) if row else None

    def list_reservas_paginated(
        self,
        filters: ReservaFilterDTO,
        pagination: PaginationParams,
        *,
        feria_id: Optional[int] = None,
        cliente_id: Optional[int] = None,
    ) -> tuple[list[tuple[Reserva, Feria, str]], int]:
        conditions = []
        if feria_id is not None:
            conditions.append(Reserva.feria_id == feria_id)
        if cliente_id is not None:
            conditions.append(Reserva.cliente_id == cliente_id)
        if filters.estado:
            conditions.append(Reserva.estado == filters.estado)
        if filters.tipo_pago:
            conditions.append(Reserva.tipo_pago == filters.tipo_pago)

        count_stmt = select(func.count(Reserva.id))
        if conditions:
            count_stmt = count_stmt.where(*conditions)
        total = db.session.execute(count_stmt).scalar_one()

        sort_col = RESERVA_SORT_COLUMNS[pagination.sort]
        order_expr = sort_col.desc() if pagination.order == "desc" else sort_col.asc()

        stmt = (
            select(Reserva, Feria, core_disenos.c.titulo)
            .join(Feria, Reserva.feria_id == Feria.id)
            .join(core_disenos, Reserva.diseno_id == core_disenos.c.id)
        )
        if conditions:
            stmt = stmt.where(*conditions)
        stmt = (
            stmt.order_by(order_expr, Reserva.id.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        rows = list(db.session.execute(stmt).all())
        return [(r[0], r[1], r[2]) for r in rows], total

    def list_unpaid_expired(self, ahora: datetime) -> list[Reserva]:
        stmt = (
            select(Reserva)
            .where(
                Reserva.estado == "ACTIVA",
                Reserva.tipo_pago == "SIN_PAGAR",
                Reserva.expira_en.is_not(None),
                Reserva.expira_en <= ahora,
            )
            .order_by(Reserva.expira_en.asc())
        )
        return list(db.session.scalars(stmt).all())

    def add(self, reserva: Reserva) -> None:
        db.session.add(reserva)

    def commit(self) -> None:
        db.session.commit()

    def rollback(self) -> None:
        db.session.rollback()
    def get_usuario_nombre(self, user_id: int) -> Optional[str]:
        stmt = select(core_usuarios.c.nombre).where(core_usuarios.c.id == user_id)
        return db.session.execute(stmt).scalar_one_or_none()