from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("catalogo", "0003_update_arte_grande_precio"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            CREATE EXTENSION IF NOT EXISTS pg_trgm SCHEMA public;

            CREATE INDEX IF NOT EXISTS idx_disenos_alertas_deficit
                ON core.disenos ((stock_minimo - stock_actual) DESC, id DESC)
                WHERE activo = TRUE AND stock_actual < stock_minimo;

            CREATE INDEX IF NOT EXISTS idx_disenos_titulo_trgm
                ON core.disenos USING gin (titulo public.gin_trgm_ops)
                WHERE activo = TRUE;
            """,
            reverse_sql="""
            DROP INDEX IF EXISTS core.idx_disenos_titulo_trgm;
            DROP INDEX IF EXISTS core.idx_disenos_alertas_deficit;
            """,
        ),
    ]