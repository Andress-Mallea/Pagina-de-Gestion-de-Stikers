from datetime import datetime, timezone

from app.extensions import db


class Venta(db.Model):
    __tablename__ = "ventas"
    __table_args__ = (
        db.CheckConstraint(
            "estado IN ('ACTIVA', 'ANULADA', 'CAMBIADA')",
            name="ck_ventas_estado_valido",
        ),
        db.CheckConstraint(
            "motivo_anulacion IS NULL OR motivo_anulacion IN ('ARREPENTIMIENTO', 'DANIO')",
            name="ck_ventas_motivo_valido",
        ),
        db.CheckConstraint("total >= 0 AND monto_recibido >= 0 AND vuelto >= 0", name="ck_ventas_montos_gte_0"),
        db.Index("idx_ventas_feria_estado_fecha", "feria_id", "estado", db.desc("creado_en")),
        db.Index("idx_ventas_cliente_fecha", "cliente_id", db.desc("creado_en")),
        db.Index("idx_ventas_feria_cajero", "feria_id", "cajero_id"),
        {"schema": "ops"},
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    codigo_comprobante = db.Column(db.String(40), nullable=False, unique=True)
    feria_id = db.Column(db.BigInteger, db.ForeignKey("ops.ferias.id"), nullable=False)
    cajero_id = db.Column(db.BigInteger, db.ForeignKey("core.usuarios.id"), nullable=False)
    cliente_id = db.Column(db.BigInteger, db.ForeignKey("core.usuarios.id"), nullable=True)
    subtotal = db.Column(db.Numeric(12, 2), nullable=False)
    descuento_promo = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    total = db.Column(db.Numeric(12, 2), nullable=False)
    monto_recibido = db.Column(db.Numeric(12, 2), nullable=False)
    vuelto = db.Column(db.Numeric(12, 2), nullable=False)
    estado = db.Column(db.String(20), nullable=False, default="ACTIVA")
    motivo_anulacion = db.Column(db.String(25), nullable=True)
    anulada_por_id = db.Column(db.BigInteger, db.ForeignKey("core.usuarios.id"), nullable=True)
    creado_en = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    items = db.relationship("VentaItem", backref="venta", lazy="selectin", cascade="all, delete-orphan")


class VentaItem(db.Model):
    __tablename__ = "venta_items"
    __table_args__ = (
        db.CheckConstraint("cantidad > 0", name="ck_venta_items_cantidad_gt_0"),
        db.CheckConstraint("precio_unitario >= 0 AND subtotal_linea >= 0", name="ck_venta_items_montos_gte_0"),
        db.Index("idx_venta_items_venta", "venta_id"),
        db.Index("idx_venta_items_categoria", "categoria_id"),
        {"schema": "ops"},
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    venta_id = db.Column(db.BigInteger, db.ForeignKey("ops.ventas.id", ondelete="CASCADE"), nullable=False)
    categoria_id = db.Column(db.SmallInteger, db.ForeignKey("core.categorias_producto.id"), nullable=False)
    diseno_regalo_id = db.Column(db.BigInteger, db.ForeignKey("core.disenos.id"), nullable=True)
    cantidad = db.Column(db.Integer, nullable=False)
    precio_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal_linea = db.Column(db.Numeric(12, 2), nullable=False)