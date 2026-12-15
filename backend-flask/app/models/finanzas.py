from datetime import datetime, timezone

from app.extensions import db


class TipoGasto(db.Model):
    __tablename__ = "tipos_gasto"
    __table_args__ = ({"schema": "ops"},)

    id = db.Column(db.SmallInteger, primary_key=True, autoincrement=True)
    codigo = db.Column(db.String(40), nullable=False, unique=True)
    nombre = db.Column(db.String(100), nullable=False)


class GastoFeria(db.Model):
    __tablename__ = "gastos_feria"
    __table_args__ = (
        db.CheckConstraint("monto > 0", name="ck_gastos_monto_gt_0"),
        db.Index("idx_gastos_feria_tipo", "feria_id", "tipo_gasto_id"),
        db.Index("idx_gastos_feria_fecha", "feria_id", db.desc("registrado_en")),
        {"schema": "ops"},
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    feria_id = db.Column(db.BigInteger, db.ForeignKey("ops.ferias.id"), nullable=False)
    tipo_gasto_id = db.Column(db.SmallInteger, db.ForeignKey("ops.tipos_gasto.id"), nullable=False)
    registrado_por_id = db.Column(db.BigInteger, db.ForeignKey("core.usuarios.id"), nullable=False)
    monto = db.Column(db.Numeric(12, 2), nullable=False)
    descripcion = db.Column(db.String(255), nullable=False, default="")
    registrado_en = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class LiquidacionFeria(db.Model):
    __tablename__ = "liquidaciones_feria"
    __table_args__ = (
        db.Index("idx_liq_recomendada_margen", "recomendada_volver", db.desc("porcentaje_margen")),
        {"schema": "ops"},
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    feria_id = db.Column(db.BigInteger, db.ForeignKey("ops.ferias.id"), nullable=False, unique=True)
    liquidada_por_id = db.Column(db.BigInteger, db.ForeignKey("core.usuarios.id"), nullable=False)
    total_ventas = db.Column(db.Numeric(12, 2), nullable=False)
    total_gastos = db.Column(db.Numeric(12, 2), nullable=False)
    ganancia_neta = db.Column(db.Numeric(12, 2), nullable=False)
    porcentaje_margen = db.Column(db.Numeric(8, 2), nullable=False)
    recomendada_volver = db.Column(db.Boolean, nullable=False)
    asignacion_por_hermano = db.Column(db.Numeric(10, 2), nullable=False)
    bono_comida_especial = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    fondo_comun = db.Column(db.Numeric(12, 2), nullable=False)
    liquidada_en = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class CierreCaja(db.Model):
    __tablename__ = "cierres_caja"
    __table_args__ = (
        db.CheckConstraint("efectivo_contado >= 0", name="ck_cierres_efectivo_gte_0"),
        db.Index("idx_cierres_feria_resp", "feria_id", "responsable_id"),
        db.Index("idx_cierres_declarado_en", db.desc("declarado_en")),
        {"schema": "ops"},
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    feria_id = db.Column(db.BigInteger, db.ForeignKey("ops.ferias.id"), nullable=False)
    responsable_id = db.Column(db.BigInteger, db.ForeignKey("core.usuarios.id"), nullable=False)
    efectivo_contado = db.Column(db.Numeric(12, 2), nullable=False)
    ventas_registradas_snapshot = db.Column(db.Numeric(12, 2), nullable=False)
    diferencia = db.Column(db.Numeric(12, 2), nullable=False)
    declarado_en = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )