from typing import Optional

from django.db.models import F

from apps.identidad.models import IdentidadOAuth, Rol, Usuario


class IdentidadRepository:
    def get_role_by_code(self, codigo: str) -> Optional[Rol]:
        return Rol.objects.filter(codigo=codigo).first()

    def get_user_by_email(self, email: str) -> Optional[Usuario]:
        return Usuario.objects.select_related("rol").filter(email=email).first()

    def get_user_by_id(self, user_id: int) -> Optional[Usuario]:
        return Usuario.objects.select_related("rol").filter(id=user_id).first()

    def create_user(
        self,
        email: str,
        nombre: str,
        rol: Rol,
        password_hash: Optional[str] = None,
    ) -> Usuario:
        usuario = Usuario.objects.create(
            email=email,
            nombre=nombre,
            password_hash=password_hash,
            rol=rol,
            activo=True,
        )
        return self.get_user_by_id(usuario.id)

    def get_oauth_identity(self, proveedor: str, proveedor_uid: str) -> Optional[IdentidadOAuth]:
        return (
            IdentidadOAuth.objects.select_related("usuario", "usuario__rol")
            .filter(proveedor=proveedor, proveedor_uid=proveedor_uid)
            .first()
        )

    def create_oauth_identity(self, usuario: Usuario, proveedor: str, proveedor_uid: str) -> IdentidadOAuth:
        return IdentidadOAuth.objects.create(
            usuario=usuario,
            proveedor=proveedor,
            proveedor_uid=proveedor_uid,
        )

    def increment_token_version(self, user_id: int) -> None:
        Usuario.objects.filter(id=user_id).update(token_version=F("token_version") + 1)