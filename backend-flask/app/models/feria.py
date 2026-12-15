from datetime import datetime, timezone

from app.extensions import db


class Feria(db.Model):
    __tablename__ = "ferias"
    __table_args__ = (
        db.CheckConstraint(
            "estado IN ('POSTULADA', 'CONFIRMADA', 'EN_CURSO', 'VENTAS_CERRADAS', 'LIQUIDADA')",
            name="ck_ferias_estado_valido",
        ),
        db.CheckConstraint("fecha_fin >= fecha_inicio", name="ck_ferias_fechas_validas"),
        db.Index("idx_ferias_estado_inicio", "estado", db.desc("fecha_inicio")),
        db.Index("idx_ferias_inicio_id", db.desc("fecha_inicio"), db.desc("id")),
        {"schema": "ops"},
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    nombre = db.Column(db.String(150), nullable=False)
    ciudad = db.Column(db.String(100), nullable=False)
    fecha_inicio = db.Column(db.Date, nullable=False)
    fecha_fin = db.Column(db.Date, nullable=False)
    cierre_dia_1 = db.Column(db.DateTime(timezone=True), nullable=False)
    estado = db.Column(db.String(20), nullable=False, default="POSTULADA")
    creado_en = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )