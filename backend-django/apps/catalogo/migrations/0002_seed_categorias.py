from decimal import Decimal

from django.db import migrations

CATEGORIAS_INICIALES = [
    ("STICKER_REGULAR", "Sticker Regular", Decimal("5.00"), True, 0),
    ("STICKER_CHIQUITO", "Sticker Chiquito", Decimal("2.00"), True, 0),
    ("PAQUETE_6", "Paquete 6x15", Decimal("15.00"), False, 0),
    ("PAQUETE_10", "Paquete 10x20", Decimal("20.00"), False, 0),
    # Precios provisionales de PIN, LLAVERO y ARTE_GRANDE: ajustar segun E2 si difieren
    ("PIN", "Pin", Decimal("15.00"), False, 30),
    ("LLAVERO", "Llavero", Decimal("20.00"), False, 30),
    ("ARTE_GRANDE", "Arte Grande", Decimal("35.00"), False, 7),
]


def seed_categorias(apps, schema_editor):
    CategoriaProducto = apps.get_model("catalogo", "CategoriaProducto")
    for codigo, nombre, precio, promo, plazo in CATEGORIAS_INICIALES:
        CategoriaProducto.objects.get_or_create(
            codigo=codigo,
            defaults={
                "nombre": nombre,
                "precio_unitario": precio,
                "aplica_promo_5x15": promo,
                "plazo_proveedor_dias": plazo,
            },
        )


def unseed_categorias(apps, schema_editor):
    CategoriaProducto = apps.get_model("catalogo", "CategoriaProducto")
    CategoriaProducto.objects.filter(codigo__in=[c[0] for c in CATEGORIAS_INICIALES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("catalogo", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_categorias, reverse_code=unseed_categorias),
    ]