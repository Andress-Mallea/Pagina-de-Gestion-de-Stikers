from django.db import models
from django.db.models import Q


class CategoriaProducto(models.Model):
    class Codigo(models.TextChoices):
        STICKER_REGULAR = "STICKER_REGULAR", "Sticker Regular"
        STICKER_CHIQUITO = "STICKER_CHIQUITO", "Sticker Chiquito"
        PAQUETE_6 = "PAQUETE_6", "Paquete 6x15"
        PAQUETE_10 = "PAQUETE_10", "Paquete 10x20"
        PIN = "PIN", "Pin"
        LLAVERO = "LLAVERO", "Llavero"
        ARTE_GRANDE = "ARTE_GRANDE", "Arte Grande"

    id = models.SmallAutoField(primary_key=True)
    codigo = models.CharField(max_length=30, choices=Codigo.choices, unique=True)
    nombre = models.CharField(max_length=80)
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)
    aplica_promo_5x15 = models.BooleanField(default=False)
    plazo_proveedor_dias = models.PositiveSmallIntegerField(default=0)

    class Meta:
        db_table = "categorias_producto"


class Diseno(models.Model):
    class TipoDemanda(models.TextChoices):
        REGULAR = "REGULAR", "Regular"
        FAVORITO = "FAVORITO", "Favorito"
    
    id = models.BigAutoField(primary_key=True)
    titulo = models.CharField(max_length=150)
    categoria = models.ForeignKey(CategoriaProducto, on_delete=models.PROTECT, related_name="disenos")
    autor = models.ForeignKey("identidad.Usuario", on_delete=models.PROTECT, related_name="disenos")
    tipo_demanda = models.CharField(max_length=20, choices=TipoDemanda.choices, default=TipoDemanda.REGULAR)
    stock_actual = models.IntegerField(default=0)
    stock_reservado = models.IntegerField(default=0)
    stock_minimo = models.IntegerField(default=6)
    es_pieza_clave = models.BooleanField(default=False)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    imagen = models.ImageField(upload_to="disenos/", null=True, blank=True)
    class Meta:
        db_table = "disenos"
        constraints = [
            models.CheckConstraint(condition=Q(stock_actual__gte=0), name="ck_diseno_stock_actual_gte_0"),
            models.CheckConstraint(condition=Q(stock_reservado__gte=0), name="ck_diseno_stock_reservado_gte_0"),
        ]
        indexes = [
            models.Index(fields=["autor", "activo", "-creado_en"], name="idx_diseno_autor_activo"),
            models.Index(fields=["categoria", "tipo_demanda"], name="idx_diseno_cat_demanda"),
        ]


class ConsentimientoDiseno(models.Model):
    id = models.BigAutoField(primary_key=True)
    diseno = models.ForeignKey(Diseno, on_delete=models.CASCADE, related_name="consentimientos")
    otorgado_por = models.ForeignKey(
        "identidad.Usuario",
        on_delete=models.PROTECT,
        related_name="consentimientos_otorgados",
    )
    beneficiario = models.ForeignKey(
        "identidad.Usuario",
        on_delete=models.PROTECT,
        related_name="consentimientos_recibidos",
    )
    activo = models.BooleanField(default=True)
    otorgado_en = models.DateTimeField(auto_now_add=True)
    revocado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "consentimientos_diseno"
        indexes = [
            models.Index(
                fields=["diseno", "beneficiario"],
                condition=Q(activo=True),
                name="idx_consent_activo",
            ),
        ]