from decimal import Decimal
from typing import Optional

from sqlalchemy import func, select

from app.common.pagination import PaginationParams
from app.dtos.finanzas_dto import GastoFilterDTO
from app.extensions import db
from app.models import CierreCaja, Feria, GastoFeria, LiquidacionFeria, TipoGasto, Venta

GASTO_SORT_COLUMNS = {
    "id": GastoFeria.id,
    "monto": GastoFeria.monto,
    "tipo_gasto_id": GastoFeria.tipo_gasto_id,
    "registrado_en": GastoFeria.registrado_en,
}


class FinanzasRepository:
    def get_feria_by_id(self, feria_id: int) -> Optional[Feria]:
        return db.session.get(Feria, feria_id)

    def list_tipos_gasto(self) -> list[TipoGasto]:
        return list(db.session.scalars(select(TipoGasto).order_by(TipoGasto.id)).all())

    def get_tipo_gasto_by_id(self, tipo_gasto_id: int) -> Optional[TipoGasto]:
        return db.session.get(TipoGasto, tipo_gasto_id)

    def list_gastos_paginated(
        self,
        feria_id: int,
        filters: GastoFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[tuple[GastoFeria, TipoGasto]], int]:
        conditions = [GastoFeria.feria_id == feria_id]
        if filters.tipo_gasto_id is not None:
            conditions.append(GastoFeria.tipo_gasto_id == filters.tipo_gasto_id)

        count_stmt = select(func.count(GastoFeria.id)).where(*conditions)
        total = db.session.execute(count_stmt).scalar_one()

        sort_col = GASTO_SORT_COLUMNS[pagination.sort]
        order_expr = sort_col.desc() if pagination.order == "desc" else sort_col.asc()

        stmt = (
            select(GastoFeria, TipoGasto)
            .join(TipoGasto, GastoFeria.tipo_gasto_id == TipoGasto.id)
            .where(*conditions)
            .order_by(order_expr, GastoFeria.id.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        rows = list(db.session.execute(stmt).all())
        return rows, total

    def sum_gastos_feria(self, feria_id: int) -> Decimal:
        stmt = select(func.coalesce(func.sum(GastoFeria.monto), 0)).where(GastoFeria.feria_id == feria_id)
        return Decimal(str(db.session.execute(stmt).scalar_one())).quantize(Decimal("0.01"))

    def sum_ventas_activas_feria(self, feria_id: int, cajero_id: Optional[int] = None) -> Decimal:
        conditions = [Venta.feria_id == feria_id, Venta.estado.in_(("ACTIVA", "CAMBIADA"))]
        if cajero_id is not None:
            conditions.append(Venta.cajero_id == cajero_id)
        stmt = select(func.coalesce(func.sum(Venta.total), 0)).where(*conditions)
        return Decimal(str(db.session.execute(stmt).scalar_one())).quantize(Decimal("0.01"))
    def get_liquidacion_by_feria_id(self, feria_id: int) -> Optional[LiquidacionFeria]:
        stmt = select(LiquidacionFeria).where(LiquidacionFeria.feria_id == feria_id)
        return db.session.scalars(stmt).first()

    def add(self, obj) -> None:
        db.session.add(obj)

    def commit(self) -> None:
        db.session.commit()
    def get_ultimo_cierre_caja(self, feria_id: int) -> Optional[CierreCaja]:
        stmt = (
            select(CierreCaja)
            .where(CierreCaja.feria_id == feria_id)
            .order_by(CierreCaja.id.desc())
            .limit(1)
        )
        return db.session.scalars(stmt).first()