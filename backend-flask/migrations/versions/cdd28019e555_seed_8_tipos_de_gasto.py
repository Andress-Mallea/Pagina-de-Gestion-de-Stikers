"""seed 8 tipos de gasto

Revision ID: cdd28019e555
Revises: 1ef3c812e322
Create Date: 2026-12-15 01:09:47.499444

"""
from alembic import op
import sqlalchemy as sa

TIPOS_GASTO_E2 = [
    ("STAND", "Alquiler y espacio de stand"),
    ("IMPRESIONES_EXTERNAS", "Impresiones externas (artes grandes)"),
    ("FABRICACION_PINES_LLAVEROS", "Fabricación de pines y llaveros"),
    ("MATERIA_PRIMA", "Materia prima (papel sticker, fotográfico y cartulinas)"),
    ("SERVICIO_CORTE", "Servicio de corte de stickers"),
    ("BOLSAS", "Bolsas compradas para la feria"),
    ("TRANSPORTE", "Transporte (preparación y día de feria)"),
    ("COMIDA_FERIA", "Comida consumida durante la feria"),
]
# revision identifiers, used by Alembic.
revision = 'cdd28019e555'
down_revision = '1ef3c812e322'
branch_labels = None
depends_on = None


def upgrade():
    tipos_table = sa.table(
        "tipos_gasto",
        sa.column("codigo", sa.String),
        sa.column("nombre", sa.String),
        schema="ops",
    )
    op.bulk_insert(
        tipos_table,
        [{"codigo": codigo, "nombre": nombre} for codigo, nombre in TIPOS_GASTO_E2],
    )


def downgrade():
    codigos = ", ".join(f"'{c}'" for c, _ in TIPOS_GASTO_E2)
    op.execute(sa.text(f"DELETE FROM ops.tipos_gasto WHERE codigo IN ({codigos})"))