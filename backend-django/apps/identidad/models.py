from django.db import models


class Rol(models.Model):
    class Codigo(models.TextChoices):
        PRODUCTOR = "PRODUCTOR", "Productor"
        CAJERA = "CAJERA", "Cajera"
        GESTOR_INVENTARIO = "GESTOR_INVENTARIO", "Gestor de Inventario"
        CLIENTE = "CLIENTE", "Cliente"
        ADMIN = "ADMIN", "Administrador"

    id = models.SmallAutoField(primary_key=True)
    codigo = models.CharField(max_length=30, choices=Codigo.choices, unique=True)
    nombre = models.CharField(max_length=80)

    class Meta:
        db_table = "roles"


class Usuario(models.Model):
    id = models.BigAutoField(primary_key=True)
    email = models.EmailField(max_length=254, unique=True)
    nombre = models.CharField(max_length=120)
    password_hash = models.CharField(max_length=255, null=True, blank=True)
    rol = models.ForeignKey(Rol, on_delete=models.PROTECT, related_name="usuarios")
    token_version = models.PositiveIntegerField(default=1)
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "usuarios"
        indexes = [
            models.Index(fields=["rol", "-creado_en"], name="idx_usuarios_rol_creado"),
        ]


class IdentidadOAuth(models.Model):
    class Proveedor(models.TextChoices):
        GITHUB = "GITHUB", "GitHub"
        GOOGLE = "GOOGLE", "Google"

    id = models.BigAutoField(primary_key=True)
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="identidades_oauth")
    proveedor = models.CharField(max_length=20, choices=Proveedor.choices)
    proveedor_uid = models.CharField(max_length=120)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "identidades_oauth"
        constraints = [
            models.UniqueConstraint(
                fields=["proveedor", "proveedor_uid"],
                name="uq_oauth_proveedor_uid",
            )
        ]
        indexes = [
            models.Index(fields=["usuario"], name="idx_oauth_usuario"),
        ]