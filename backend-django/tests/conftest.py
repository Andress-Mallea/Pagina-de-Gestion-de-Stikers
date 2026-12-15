from django.db.backends.signals import connection_created
from django.dispatch import receiver


@receiver(connection_created)
def ensure_test_schemas(sender, connection, **kwargs):
    """
    Asegura que los esquemas `core` y `ops` (y la tabla espejo de lectura `ops.ferias`)
    existan en la base temporal de pytest-django.
    """
    if connection.alias == "__no_db__":
        return

    db_name = connection.settings_dict.get("NAME") or ""
    if db_name.startswith("test_"):
        with connection.cursor() as cursor:
            cursor.execute("CREATE SCHEMA IF NOT EXISTS core;")
            cursor.execute("CREATE SCHEMA IF NOT EXISTS ops;")
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS ops.ferias (
                    id BIGSERIAL PRIMARY KEY,
                    nombre VARCHAR(150) NOT NULL,
                    ciudad VARCHAR(100) NOT NULL DEFAULT 'Santa Cruz',
                    fecha_inicio DATE NOT NULL,
                    fecha_fin DATE NOT NULL,
                    cierre_dia_1 TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    estado VARCHAR(20) NOT NULL DEFAULT 'POSTULADA',
                    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )
            cursor.execute("SET search_path TO core, public;")