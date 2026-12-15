from datetime import datetime, timezone

from sqlalchemy import text

from app.extensions import db


class Reserva(db.Model):
    __tablename__ = "reservas"
    __table_args__ = (
        db.CheckConstraint("cantidad > 0", name="ck_reservas_cantidad_gt_0"),
        db.CheckConstraint("tipo_pago IN ('PAGADA', 'SIN_PAGAR')", name="ck_reservas_tipo_pago_valido"),
        db.CheckConstraint(
            "estado IN ('ACTIVA', 'ENTREGADA', 'EXPIRADA', 'CANCELADA')",
            name="ck_reservas_estado_valido",
        ),
        db.Index("idx_reservas_cliente_fecha", "cliente_id", db.desc("creado_en")),
        db.Index(
            "idx_reservas_impagas_expira",
            "expira_en",
            postgresql_where=text("estado = 'ACTIVA' AND tipo_pago = 'SIN_PAGAR'"),
        ),
        {"schema": "ops"},
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    feria_id = db.Column(db.BigInteger, db.ForeignKey("ops.ferias.id"), nullable=False)
    cliente_id = db.Column(db.BigInteger, nullable=True, index=True)
    nombre_cliente = db.Column(db.String(120), nullable=True)
    diseno_id = db.Column(db.BigInteger, db.ForeignKey("core.disenos.id"), nullable=False)
    cantidad = db.Column(db.Integer, nullable=False)
    tipo_pago = db.Column(db.String(20), nullable=False)
    estado = db.Column(db.String(20), nullable=False, default="ACTIVA")
    expira_en = db.Column(db.DateTime(timezone=True), nullable=True)
    creado_en = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )