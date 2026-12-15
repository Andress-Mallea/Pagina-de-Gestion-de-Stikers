"""reservas nombre_cliente y cliente_id nullable

Revision ID: 8f256c9bfc43
Revises: 5e8c9a74ac1d
Create Date: 2026-12-15 19:51:56.684249

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '8f256c9bfc43'
down_revision = '5e8c9a74ac1d'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        "reservas",
        "cliente_id",
        existing_type=sa.BigInteger(),
        nullable=True,
        schema="ops",
    )
    op.add_column(
        "reservas",
        sa.Column("nombre_cliente", sa.String(length=120), nullable=True),
        schema="ops",
    )


def downgrade():
    # Nota: el downgrade exige que no existan filas con cliente_id IS NULL
    op.drop_column("reservas", "nombre_cliente", schema="ops")
    op.alter_column(
        "reservas",
        "cliente_id",
        existing_type=sa.BigInteger(),
        nullable=False,
        schema="ops",
    )