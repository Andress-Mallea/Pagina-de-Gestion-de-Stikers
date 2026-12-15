from decimal import Decimal

from django.db import migrations


def actualizar_precio_arte(apps, schema_editor):
    CategoriaProducto = apps.get_model("catalogo", "CategoriaProducto")
    CategoriaProducto.objects.filter(codigo="ARTE_GRANDE").update(precio_unitario=Decimal("30.00"))


def revertir_precio_arte(apps, schema_editor):
    CategoriaProducto = apps.get_model("catalogo", "CategoriaProducto")
    CategoriaProducto.objects.filter(codigo="ARTE_GRANDE").update(precio_unitario=Decimal("35.00"))


class Migration(migrations.Migration):
    dependencies = [
        ("catalogo", "0002_seed_categorias"),
    ]

    operations = [
        migrations.RunPython(actualizar_precio_arte, reverse_code=revertir_precio_arte),
    ]