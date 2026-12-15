"""
Referencias mínimas de solo lectura a tablas propiedad de Django (esquema `core`).
Permiten declarar llaves foráneas físicas desde `ops.*` hacia `core.*` sin que
Alembic intente gestionar ni modificar tablas de `core` (filtradas en migrations/env.py).
"""
from app.extensions import db

core_usuarios = db.Table(
    "usuarios",
    db.metadata,
    db.Column("id", db.BigInteger, primary_key=True),
    db.Column("email", db.String(254)),
    db.Column("nombre", db.String(120)),
    schema="core",
    keep_existing=True,
)

core_categorias_producto = db.Table(
    "categorias_producto",
    db.metadata,
    db.Column("id", db.SmallInteger, primary_key=True),
    db.Column("codigo", db.String(30)),
    db.Column("nombre", db.String(80)),
    db.Column("precio_unitario", db.Numeric(10, 2)),
    db.Column("aplica_promo_5x15", db.Boolean),
    schema="core",
    keep_existing=True,
)

core_disenos = db.Table(
    "disenos",
    db.metadata,
    db.Column("id", db.BigInteger, primary_key=True),
    db.Column("titulo", db.String(150)),
    db.Column("categoria_id", db.SmallInteger),
    db.Column("stock_actual", db.Integer),
    db.Column("stock_reservado", db.Integer),
    schema="core",
    keep_existing=True,
)