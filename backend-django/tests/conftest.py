from django.db.backends.signals import connection_created
from django.dispatch import receiver


@receiver(connection_created)
def ensure_test_schemas(sender, connection, **kwargs):
    """
    Asegura que los esquemas `core` y `ops` existan en la base temporal
    de pytest-django (ignorando la conexión administrativa `__no_db__`).
    """
    if connection.alias == "__no_db__":
        return

    db_name = connection.settings_dict.get("NAME") or ""
    if db_name.startswith("test_"):
        with connection.cursor() as cursor:
            cursor.execute("CREATE SCHEMA IF NOT EXISTS core;")
            cursor.execute("CREATE SCHEMA IF NOT EXISTS ops;")
            cursor.execute("SET search_path TO core, public;")