from django.db import transaction

from apps.admin_panel.dtos import (
    AdminInventarioFilterDTO,
    AdminUsuarioFilterDTO,
    UpdateUsuarioAdminDTO,
    serialize_ranking_diseno,
    serialize_rol,
    serialize_usuario_admin,
)
from apps.admin_panel.repositories import AdminPanelRepository
from common.auth import AuthUser
from common.errors import BusinessRuleError, NotFoundError
from common.pagination import PaginationParams, build_paginated_response


class AdminPanelService:
    """Casos de uso de administración en Django (Vista Admin 1 + Usuarios y Roles)."""

    def __init__(self, repo: AdminPanelRepository | None = None) -> None:
        self.repo = repo or AdminPanelRepository()

    def get_inventario_ranking(
        self,
        filters: AdminInventarioFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        items, total, resumen = self.repo.list_inventario_ranking(filters, pagination)
        payload = build_paginated_response(items, total, pagination, serialize_ranking_diseno)
        payload["resumen"] = resumen
        return payload

    def list_roles(self) -> list[dict]:
        return [serialize_rol(r) for r in self.repo.list_roles()]

    def list_usuarios(
        self,
        filters: AdminUsuarioFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        items, total, proveedores_map = self.repo.list_usuarios(filters, pagination)
        return build_paginated_response(
            items,
            total,
            pagination,
            lambda u: serialize_usuario_admin(u, proveedores_map.get(u.id, [])),
        )

    @transaction.atomic
    def update_usuario(
        self,
        user_id: int,
        dto: UpdateUsuarioAdminDTO,
        actor: AuthUser,
    ) -> dict:
        usuario = self.repo.get_usuario_by_id(user_id)
        if not usuario:
            raise NotFoundError("El usuario solicitado no existe.", "USUARIO_NO_ENCONTRADO")

        if usuario.id == actor.id:
            if dto.rol is not None and dto.rol != "ADMIN":
                raise BusinessRuleError(
                    mensaje="Un administrador no puede quitarse su propio rol ADMIN.",
                    codigo="AUTO_MODIFICACION_ADMIN_PROHIBIDA",
                    campo="rol",
                )
            if dto.activo is False:
                raise BusinessRuleError(
                    mensaje="Un administrador no puede desactivar su propia cuenta.",
                    codigo="AUTO_MODIFICACION_ADMIN_PROHIBIDA",
                    campo="activo",
                )

        cambio_seguridad = False

        if dto.rol is not None and dto.rol != usuario.rol.codigo:
            nuevo_rol = self.repo.get_rol_by_codigo(dto.rol)
            if not nuevo_rol:
                raise NotFoundError("El rol solicitado no existe.", "ROL_NO_ENCONTRADO", "rol")
            usuario.rol = nuevo_rol
            cambio_seguridad = True

        if dto.activo is not None and dto.activo != usuario.activo:
            usuario.activo = dto.activo
            cambio_seguridad = True

        if cambio_seguridad:
            # Invalida sesiones/refresh previos para aplicar el cambio de permisos en Django y Flask
            usuario.token_version += 1

        actualizado = self.repo.save_usuario_admin(usuario)
        proveedores = self.repo.get_oauth_providers_map([actualizado.id]).get(actualizado.id, [])
        return serialize_usuario_admin(actualizado, proveedores)