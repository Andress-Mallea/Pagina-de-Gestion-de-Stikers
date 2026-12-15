from django.db import models
from django.db.models import Q


class LoteImpresion(models.Model):
    id = models.BigAutoField(primary_key=True)
    diseno = models.ForeignKey("catalogo.Diseno", on_delete=models.PROTECT, related_name="lotes")
    productor = models.ForeignKey("identidad.Usuario", on_delete=models.PROTECT, related_name="lotes")
    cantidad = models.PositiveIntegerField()
    fecha_lote = models.DateField()
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "lotes_impresion"
        constraints = [
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="ck_lote_cantidad_gt_0"),
        ]
        indexes = [
            models.Index(fields=["diseno", "-fecha_lote"], name="idx_lote_diseno_fecha"),
            models.Index(fields=["productor", "-fecha_lote"], name="idx_lote_productor_fecha"),
        ]


class PedidoProveedor(models.Model):
    class Estado(models.TextChoices):
        SOLICITADO = "SOLICITADO", "Solicitado"
        RECIBIDO = "RECIBIDO", "Recibido"
        CANCELADO = "CANCELADO", "Cancelado"

    id = models.BigAutoField(primary_key=True)
    # Referencia lógica a ops.ferias.id (sin FK física para evitar ciclos de migración core <-> ops)
    feria_id = models.BigIntegerField(db_index=True)
    categoria = models.ForeignKey("catalogo.CategoriaProducto", on_delete=models.PROTECT, related_name="pedidos")
    productor = models.ForeignKey("identidad.Usuario", on_delete=models.PROTECT, related_name="pedidos_proveedor")
    cantidad = models.PositiveIntegerField()
    fecha_pedido = models.DateField()
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.SOLICITADO)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pedidos_proveedor"
        constraints = [
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="ck_pedido_cantidad_gt_0"),
        ]
        indexes = [
            models.Index(fields=["feria_id", "categoria"], name="idx_pedido_feria_cat"),
            models.Index(fields=["productor", "-fecha_pedido"], name="idx_pedido_prod_fecha"),
        ]