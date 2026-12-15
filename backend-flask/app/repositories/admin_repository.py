from decimal import Decimal

from sqlalchemy import case, func, or_, select

from app.common.pagination import PaginationParams
from app.dtos.admin_dto import (
    AuditoriaAnulacionFilterDTO,
    AuditoriaCajaFilterDTO,
    RentabilidadFilterDTO,
)
from app.extensions import db
from app.models import (
    CierreCaja,
    Feria,
    GastoFeria,
    LiquidacionFeria,
    TipoGasto,
    Venta,
    core_usuarios,
)

RENTABILIDAD_SORT_COLUMNS = {
    "id": LiquidacionFeria.id,
    "fecha_inicio": Feria.fecha_inicio,
    "total_ventas": LiquidacionFeria.total_ventas,
    "total_gastos": LiquidacionFeria.total_gastos,
    "ganancia_neta": LiquidacionFeria.ganancia_neta,
    "porcentaje_margen": LiquidacionFeria.porcentaje_margen,
    "fondo_comun": LiquidacionFeria.fondo_comun,
    "liquidada_en": LiquidacionFeria.liquidada_en,
}

CIERRE_SORT_COLUMNS = {
    "id": CierreCaja.id,
    "declarado_en": CierreCaja.declarado_en,
    "diferencia": CierreCaja.diferencia,
    "efectivo_contado": CierreCaja.efectivo_contado,
    "ventas_registradas_snapshot": CierreCaja.ventas_registradas_snapshot,
}

ANULACION_SORT_COLUMNS = {
    "id": Venta.id,
    "creado_en": Venta.creado_en,
    "total": Venta.total,
    "estado": Venta.estado,
}


def _to_money(value) -> str:
    return str(Decimal(str(value or 0)).quantize(Decimal("0.01")))


class AdminRepository:
    def _rentabilidad_conditions(self, filters: RentabilidadFilterDTO) -> list:
        conditions = []
        if filters.ciudad:
            conditions.append(Feria.ciudad.ilike(f"%{filters.ciudad}%"))
        if filters.recomendada_volver is not None:
            conditions.append(LiquidacionFeria.recomendada_volver == filters.recomendada_volver)
        if filters.desde:
            conditions.append(Feria.fecha_inicio >= filters.desde)
        if filters.hasta:
            conditions.append(Feria.fecha_inicio <= filters.hasta)
        if filters.q:
            pattern = f"%{filters.q}%"
            conditions.append(or_(Feria.nombre.ilike(pattern), Feria.ciudad.ilike(pattern)))
        return conditions

    def list_rentabilidad_ferias(
        self,
        filters: RentabilidadFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[tuple[LiquidacionFeria, Feria]], int, dict, list[dict]]:
        conditions = self._rentabilidad_conditions(filters)

        agg_stmt = select(
            func.count(LiquidacionFeria.id),
            func.coalesce(func.sum(case((LiquidacionFeria.recomendada_volver.is_(True), 1), else_=0)), 0),
            func.coalesce(func.sum(LiquidacionFeria.total_ventas), 0),
            func.coalesce(func.sum(LiquidacionFeria.total_gastos), 0),
            func.coalesce(func.sum(LiquidacionFeria.ganancia_neta), 0),
            func.coalesce(func.sum(LiquidacionFeria.fondo_comun), 0),
        ).select_from(LiquidacionFeria).join(Feria, LiquidacionFeria.feria_id == Feria.id)

        if conditions:
            agg_stmt = agg_stmt.where(*conditions)

        agg = db.session.execute(agg_stmt).one()
        total = int(agg[0])
        resumen = {
            "total_ferias_liquidadas": total,
            "ferias_recomendadas": int(agg[1]),
            "total_ventas": _to_money(agg[2]),
            "total_gastos": _to_money(agg[3]),
            "ganancia_neta_total": _to_money(agg[4]),
            "fondo_comun_total": _to_money(agg[5]),
        }

        sort_col = RENTABILIDAD_SORT_COLUMNS[pagination.sort]
        order_expr = sort_col.desc() if pagination.order == "desc" else sort_col.asc()

        stmt = select(LiquidacionFeria, Feria).join(Feria, LiquidacionFeria.feria_id == Feria.id)
        if conditions:
            stmt = stmt.where(*conditions)
        stmt = (
            stmt.order_by(order_expr, LiquidacionFeria.id.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        rows = [(r[0], r[1]) for r in db.session.execute(stmt).all()]

        # Desglose agregado por los 8 rubros de gasto para las ferias filtradas
        feria_ids_subq = select(LiquidacionFeria.feria_id).join(Feria, LiquidacionFeria.feria_id == Feria.id)
        if conditions:
            feria_ids_subq = feria_ids_subq.where(*conditions)

        gastos_stmt = (
            select(
                TipoGasto.id,
                TipoGasto.codigo,
                TipoGasto.nombre,
                func.coalesce(func.sum(GastoFeria.monto), 0).label("total_monto"),
            )
            .outerjoin(
                GastoFeria,
                (GastoFeria.tipo_gasto_id == TipoGasto.id) & (GastoFeria.feria_id.in_(feria_ids_subq)),
            )
            .group_by(TipoGasto.id, TipoGasto.codigo, TipoGasto.nombre)
            .order_by(TipoGasto.id.asc())
        )
        desglose = [
            {
                "tipo_gasto_id": r[0],
                "codigo": r[1],
                "nombre": r[2],
                "total_monto": _to_money(r[3]),
            }
            for r in db.session.execute(gastos_stmt).all()
        ]

        return rows, total, resumen, desglose

    def list_auditoria_caja(
        self,
        filters: AuditoriaCajaFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[tuple[CierreCaja, Feria, str, str]], int, dict]:
        conditions = []
        if filters.feria_id is not None:
            conditions.append(CierreCaja.feria_id == filters.feria_id)
        if filters.responsable_id is not None:
            conditions.append(CierreCaja.responsable_id == filters.responsable_id)
        if filters.solo_con_diferencia is True:
            conditions.append(CierreCaja.diferencia != Decimal("0.00"))
        elif filters.solo_con_diferencia is False:
            conditions.append(CierreCaja.diferencia == Decimal("0.00"))

        agg_stmt = select(
            func.count(CierreCaja.id),
            func.coalesce(func.sum(case((CierreCaja.diferencia != Decimal("0.00"), 1), else_=0)), 0),
            func.coalesce(func.sum(CierreCaja.diferencia), 0),
            func.coalesce(func.sum(case((CierreCaja.diferencia < Decimal("0.00"), CierreCaja.diferencia), else_=0)), 0),
        )
        if conditions:
            agg_stmt = agg_stmt.where(*conditions)

        agg = db.session.execute(agg_stmt).one()
        total = int(agg[0])
        resumen = {
            "total_cierres": total,
            "cierres_con_diferencia": int(agg[1]),
            "diferencia_neta_total": _to_money(agg[2]),
            "faltante_total": _to_money(agg[3]),
        }

        sort_col = CIERRE_SORT_COLUMNS[pagination.sort]
        order_expr = sort_col.desc() if pagination.order == "desc" else sort_col.asc()

        stmt = (
            select(CierreCaja, Feria, core_usuarios.c.nombre, core_usuarios.c.email)
            .join(Feria, CierreCaja.feria_id == Feria.id)
            .join(core_usuarios, CierreCaja.responsable_id == core_usuarios.c.id)
        )
        if conditions:
            stmt = stmt.where(*conditions)
        stmt = (
            stmt.order_by(order_expr, CierreCaja.id.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        rows = [(r[0], r[1], r[2], r[3]) for r in db.session.execute(stmt).all()]
        return rows, total, resumen

    def list_auditoria_anulaciones(
        self,
        filters: AuditoriaAnulacionFilterDTO,
        pagination: PaginationParams,
    ) -> tuple[list[tuple[Venta, Feria, str, str | None]], int, dict]:
        conditions = [Venta.estado.in_(("ANULADA", "CAMBIADA"))]
        if filters.feria_id is not None:
            conditions.append(Venta.feria_id == filters.feria_id)
        if filters.estado:
            conditions.append(Venta.estado == filters.estado)
        if filters.motivo:
            conditions.append(Venta.motivo_anulacion == filters.motivo)
        if filters.anulada_por_id is not None:
            conditions.append(Venta.anulada_por_id == filters.anulada_por_id)

        agg_stmt = select(
            func.count(Venta.id),
            func.coalesce(func.sum(case((Venta.estado == "ANULADA", 1), else_=0)), 0),
            func.coalesce(func.sum(case((Venta.estado == "CAMBIADA", 1), else_=0)), 0),
            func.coalesce(func.sum(case((Venta.estado == "ANULADA", Venta.total), else_=0)), 0),
        ).where(*conditions)

        agg = db.session.execute(agg_stmt).one()
        total = int(agg[0])
        resumen = {
            "total_registros": total,
            "total_anuladas": int(agg[1]),
            "total_cambiadas": int(agg[2]),
            "monto_anulado_total": _to_money(agg[3]),
        }

        cajero_u = core_usuarios.alias("cajero_u")
        anul_u = core_usuarios.alias("anul_u")

        sort_col = ANULACION_SORT_COLUMNS[pagination.sort]
        order_expr = sort_col.desc() if pagination.order == "desc" else sort_col.asc()

        stmt = (
            select(Venta, Feria, cajero_u.c.nombre, anul_u.c.nombre)
            .join(Feria, Venta.feria_id == Feria.id)
            .join(cajero_u, Venta.cajero_id == cajero_u.c.id)
            .outerjoin(anul_u, Venta.anulada_por_id == anul_u.c.id)
            .where(*conditions)
            .order_by(order_expr, Venta.id.desc())
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
        rows = [(r[0], r[1], r[2], r[3]) for r in db.session.execute(stmt).all()]
        return rows, total, resumen