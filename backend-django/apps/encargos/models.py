from django.db import models
from django.core.validators import MinValueValidator

class Encargo(models.Model):
    class TipoEncargo(models.TextChoices):
        NUEVO = "NUEVO", "Diseño nuevo"
        EXISTENTE = "EXISTENTE", "Diseño existente"
    class EtiquetaContenido(models.TextChoices):
        APTO = "APTO", "Apto"
        NSFW = "NSFW", "NSFW"
        IMPUDICO = "IMPUDICO", "Impúdico"
        VIOLENTO = "VIOLENTO", "Violento"

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        ACEPTADO = "ACEPTADO", "Aceptado"
        RECHAZADO = "RECHAZADO", "Rechazado"
        CANCELADO = "CANCELADO", "Cancelado"
        ENTREGADO = "ENTREGADO", "Entregado"

    id = models.BigAutoField(primary_key=True)
    cliente = models.ForeignKey("identidad.Usuario", on_delete=models.PROTECT, related_name="encargos_cliente")
    productor = models.ForeignKey(
        "identidad.Usuario",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encargos_productor",
    )
    descripcion = models.TextField()
    etiqueta_contenido = models.CharField(
        max_length=20,
        choices=EtiquetaContenido.choices,
        default=EtiquetaContenido.APTO,
    )
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    diseno_reservado = models.ForeignKey(
        "catalogo.Diseno",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="encargos_reservados",
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    tipo_encargo = models.CharField(
        max_length=20,
        choices=TipoEncargo.choices,
        default=TipoEncargo.NUEVO,
    )
    cantidad = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    class Meta:
        db_table = "encargos"
        indexes = [
            models.Index(fields=["cliente", "-creado_en"], name="idx_encargo_cliente_fecha"),
            models.Index(fields=["estado", "-creado_en"], name="idx_encargo_estado_fecha"),
        ]