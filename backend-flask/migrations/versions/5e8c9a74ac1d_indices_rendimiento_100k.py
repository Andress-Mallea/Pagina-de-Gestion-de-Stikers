"""indices rendimiento 100k

Revision ID: 5e8c9a74ac1d
Revises: cdd28019e555
Create Date: 2026-12-15 05:01:21.360242

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5e8c9a74ac1d'
down_revision = 'cdd28019e555'
branch_labels = None
depends_on = None


def upgrade():
    op.execute(sa.text("CREATE EXTENSION IF NOT EXISTS pg_trgm SCHEMA public"))
    op.execute(
        sa.text(
            """
            CREATE INDEX IF NOT EXISTS idx_ventas_anulaciones_fecha
                ON ops.ventas (creado_en DESC, id DESC)
                WHERE estado IN ('ANULADA', 'CAMBIADA')
            """
        )
    )
    op.execute(
        sa.text(
            """
            CREATE INDEX IF NOT EXISTS idx_cierres_con_diferencia_fecha
                ON ops.cierres_caja (declarado_en DESC, id DESC)
                WHERE diferencia <> 0
            """
        )
    )
    op.execute(
        sa.text(
            """
            CREATE INDEX IF NOT EXISTS idx_reservas_feria_fecha
                ON ops.reservas (feria_id, creado_en DESC, id DESC)
            """
        )
    )
    op.execute(
        sa.text(
            """
            CREATE INDEX IF NOT EXISTS idx_ferias_nombre_trgm
                ON ops.ferias USING gin (nombre public.gin_trgm_ops)
            """
        )
    )
    op.execute(
        sa.text(
            """
            CREATE INDEX IF NOT EXISTS idx_ferias_ciudad_trgm
                ON ops.ferias USING gin (ciudad public.gin_trgm_ops)
            """
        )
    )


def downgrade():
    op.execute(sa.text("DROP INDEX IF EXISTS ops.idx_ferias_ciudad_trgm"))
    op.execute(sa.text("DROP INDEX IF EXISTS ops.idx_ferias_nombre_trgm"))
    op.execute(sa.text("DROP INDEX IF EXISTS ops.idx_reservas_feria_fecha"))
    op.execute(sa.text("DROP INDEX IF EXISTS ops.idx_cierres_con_diferencia_fecha"))
    op.execute(sa.text("DROP INDEX IF EXISTS ops.idx_ventas_anulaciones_fecha"))