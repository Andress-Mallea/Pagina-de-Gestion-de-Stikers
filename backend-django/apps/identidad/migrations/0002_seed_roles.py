from django.db import migrations

ROLES_INICIALES = [
    ("PRODUCTOR", "Productor"),
    ("CAJERA", "Cajera"),
    ("GESTOR_INVENTARIO", "Gestor de Inventario"),
    ("CLIENTE", "Cliente"),
    ("ADMIN", "Administrador"),
]


def seed_roles(apps, schema_editor):
    Rol = apps.get_model("identidad", "Rol")
    for codigo, nombre in ROLES_INICIALES:
        Rol.objects.get_or_create(codigo=codigo, defaults={"nombre": nombre})


def unseed_roles(apps, schema_editor):
    Rol = apps.get_model("identidad", "Rol")
    Rol.objects.filter(codigo__in=[c for c, _ in ROLES_INICIALES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("identidad", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_roles, reverse_code=unseed_roles),
    ]