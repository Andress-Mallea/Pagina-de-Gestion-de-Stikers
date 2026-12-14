from django.db import models
from django.db.models import Q


class ConteoFeria(models.Model):
    id = models.BigAutoField(primary_key=True)
    # Referencia lógica a ops.ferias.id
    feria_id = models.BigIntegerField(db_index=True)
    diseno = models.ForeignKey("catalogo.Diseno", on_delete=models.PROTECT, related_name="conteos")
    gestor = models.ForeignKey("identidad.Usuario", on_delete=models.PROTECT, related_name="conteos_registrados")
    cantidad_inicial = models.PositiveIntegerField()
    reimpresiones_intermedias = models.PositiveIntegerField(default=0)
    cantidad_final = models.PositiveIntegerField(null=True, blank=True)
    registrado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "conteos_feria"
        constraints = [
            models.UniqueConstraint(fields=["feria_id", "diseno"], name="uq_conteo_feria_diseno"),
        ]
        indexes = [
            models.Index(fields=["feria_id", "-registrado_en"], name="idx_conteo_feria_fecha"),
        ]


class Merma(models.Model):
    class TipoResolucion(models.TextChoices):
        PRECIO_BS1 = "PRECIO_BS1", "Sticker vendible a Bs 1"
        DESCUENTO = "DESCUENTO", "Descuento hasta 80%"
        PERDIDA = "PERDIDA", "Pérdida total"
        BAJA_VENDIDO = "BAJA_VENDIDO", "Baja como vendido"

    id = models.BigAutoField(primary_key=True)
    diseno = models.ForeignKey("catalogo.Diseno", on_delete=models.PROTECT, related_name="mermas")
    gestor = models.ForeignKey("identidad.Usuario", on_delete=models.PROTECT, related_name="mermas_registradas")
    cantidad = models.PositiveIntegerField()
    tipo_resolucion = models.CharField(max_length=20, choices=TipoResolucion.choices)
    descuento_porcentaje = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    precio_liquidacion = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    registrado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "mermas"
        constraints = [
            models.CheckConstraint(condition=Q(cantidad__gt=0), name="ck_merma_cantidad_gt_0"),
        ]
        indexes = [
            models.Index(fields=["diseno", "-registrado_en"], name="idx_merma_diseno_fecha"),
            models.Index(fields=["tipo_resolucion", "-registrado_en"], name="idx_merma_tipo_fecha"),
        ]