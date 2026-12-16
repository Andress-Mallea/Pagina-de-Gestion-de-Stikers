from django.db import transaction
from django.utils import timezone

from apps.catalogo.dtos import (
    CatalogoPublicoFilterDTO,
    CreateDisenoDTO,
    DisenoFilterDTO,
    GrantConsentDTO,
    UpdateDisenoDTO,
    serialize_consentimiento,
    serialize_diseno_interno,
    serialize_diseno_publico,
    UpdateCategoriaPrecioDTO,
    serialize_categoria
)
from apps.catalogo.repositories import CatalogoRepository
from common.auth import AuthUser
from common.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from common.pagination import PaginationParams, build_paginated_response
from common.rules_config import ETIQUETAS_CONTENIDO_PROHIBIDAS, LOTES_LIMITES

RN01_MENSAJE = "Solo el autor o alguien con su consentimiento explícito puede modificar este diseño."


class CatalogoService:
    def __init__(self, repo: CatalogoRepository | None = None) -> None:
        self.repo = repo or CatalogoRepository()

    def _assert_can_modify_diseno(self, diseno, actor: AuthUser) -> None:
        """RN-01: exige autoría directa o consentimiento activo emitido por el autor."""
        if diseno.autor_id == actor.id:
            return
        if self.repo.has_active_consent(diseno.id, actor.id):
            return
        raise ForbiddenError(
            mensaje=RN01_MENSAJE,
            codigo="AUTORIA_SIN_CONSENTIMIENTO",
            campo="autor_id",
        )

    def _resolve_default_stock_minimo(self, tipo_demanda: str, es_pieza_clave: bool) -> int:
        limites = LOTES_LIMITES[tipo_demanda]
        if tipo_demanda == "FAVORITO" and es_pieza_clave:
            return limites["stock_minimo_pieza_clave"]
        return limites["stock_minimo"]

    def list_catalogo_publico(
        self,
        filters: CatalogoPublicoFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        items, total = self.repo.list_catalogo_publico(filters, pagination)
        payload = build_paginated_response(items, total, pagination, serialize_diseno_publico)
        payload["reglas_contenido"] = {
            "etiquetas_prohibidas": sorted(ETIQUETAS_CONTENIDO_PROHIBIDAS),
            "politica": "No se aceptan encargos con contenido NSFW, impúdico o violento.",
        }
        return payload

    def list_disenos(
        self,
        filters: DisenoFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        items, total = self.repo.list_disenos_internos(filters, pagination)
        return build_paginated_response(items, total, pagination, serialize_diseno_interno)

    def get_diseno(self, diseno_id: int) -> dict:
        diseno = self.repo.get_diseno_by_id(diseno_id)
        if not diseno:
            raise NotFoundError("El diseño solicitado no existe.", "DISENO_NO_ENCONTRADO")
        return serialize_diseno_interno(diseno)

    @transaction.atomic
    def create_diseno(self, dto: CreateDisenoDTO, actor: AuthUser) -> dict:
        categoria = self.repo.get_categoria_by_id(dto.categoria_id)
        if not categoria:
            raise NotFoundError("La categoría de producto no existe.", "CATEGORIA_NO_ENCONTRADA", "categoria_id")

        stock_minimo = (
            dto.stock_minimo
            if dto.stock_minimo is not None
            else self._resolve_default_stock_minimo(dto.tipo_demanda, dto.es_pieza_clave)
        )

        diseno = self.repo.create_diseno(
            titulo=dto.titulo,
            categoria=categoria,
            autor_id=actor.id,
            tipo_demanda=dto.tipo_demanda,
            stock_actual=dto.stock_actual,
            stock_minimo=stock_minimo,  
            es_pieza_clave=dto.es_pieza_clave,
            imagen=dto.imagen,
        )
        return serialize_diseno_interno(diseno)

    @transaction.atomic
    def update_diseno(self, diseno_id: int, dto: UpdateDisenoDTO, actor: AuthUser) -> dict:
        diseno = self.repo.get_diseno_by_id(diseno_id)
        if not diseno:
            raise NotFoundError("El diseño solicitado no existe.", "DISENO_NO_ENCONTRADO")

        self._assert_can_modify_diseno(diseno, actor)

        if dto.categoria_id is not None:
            categoria = self.repo.get_categoria_by_id(dto.categoria_id)
            if not categoria:
                raise NotFoundError("La categoría de producto no existe.", "CATEGORIA_NO_ENCONTRADA", "categoria_id")
            diseno.categoria = categoria

        if dto.titulo is not None:
            diseno.titulo = dto.titulo
        if dto.tipo_demanda is not None:
            diseno.tipo_demanda = dto.tipo_demanda
        if dto.stock_minimo is not None:
            diseno.stock_minimo = dto.stock_minimo
        if dto.es_pieza_clave is not None:
            diseno.es_pieza_clave = dto.es_pieza_clave
        if dto.activo is not None:
            diseno.activo = dto.activo
        if dto.imagen is not None:
            diseno.imagen = dto.imagen
        updated = self.repo.save_diseno(diseno)
        return serialize_diseno_interno(updated)

    @transaction.atomic
    def deactivate_diseno(self, diseno_id: int, actor: AuthUser) -> None:
        diseno = self.repo.get_diseno_by_id(diseno_id)
        if not diseno:
            raise NotFoundError("El diseño solicitado no existe.", "DISENO_NO_ENCONTRADO")

        self._assert_can_modify_diseno(diseno, actor)

        diseno.activo = False
        self.repo.save_diseno(diseno)

    def list_consents(self, diseno_id: int, actor: AuthUser) -> list[dict]:
        diseno = self.repo.get_diseno_by_id(diseno_id)
        if not diseno:
            raise NotFoundError("El diseño solicitado no existe.", "DISENO_NO_ENCONTRADO")

        if diseno.autor_id != actor.id and actor.rol != "ADMIN":
            raise ForbiddenError(
                mensaje=RN01_MENSAJE,
                codigo="AUTORIA_SIN_CONSENTIMIENTO",
                campo="autor_id",
            )

        return [serialize_consentimiento(c) for c in self.repo.list_consents_for_diseno(diseno_id)]

    @transaction.atomic
    def grant_consent(self, diseno_id: int, dto: GrantConsentDTO, actor: AuthUser) -> dict:
        diseno = self.repo.get_diseno_by_id(diseno_id)
        if not diseno:
            raise NotFoundError("El diseño solicitado no existe.", "DISENO_NO_ENCONTRADO")

        if diseno.autor_id != actor.id:
            raise ForbiddenError(
                mensaje=RN01_MENSAJE,
                codigo="AUTORIA_SIN_CONSENTIMIENTO",
                campo="autor_id",
            )

        if dto.beneficiario_id == actor.id:
            raise ValidationError(
                mensaje="El autor no necesita otorgarse consentimiento a sí mismo.",
                codigo="CONSENTIMIENTO_PROPIO_INVALIDO",
                campo="beneficiario_id",
            )

        beneficiario = self.repo.get_usuario_activo_by_id(dto.beneficiario_id)
        if not beneficiario:
            raise NotFoundError("El usuario beneficiario no existe o está inactivo.", "USUARIO_NO_ENCONTRADO", "beneficiario_id")

        if self.repo.has_active_consent(diseno.id, beneficiario.id):
            raise ConflictError(
                mensaje="Este usuario ya cuenta con un consentimiento activo para el diseño.",
                codigo="CONSENTIMIENTO_DUPLICADO",
                campo="beneficiario_id",
            )

        consent = self.repo.create_consent(
            diseno_id=diseno.id,
            otorgado_por_id=actor.id,
            beneficiario_id=beneficiario.id,
        )
        return serialize_consentimiento(consent)

    @transaction.atomic
    def revoke_consent(self, diseno_id: int, consentimiento_id: int, actor: AuthUser) -> None:
        diseno = self.repo.get_diseno_by_id(diseno_id)
        if not diseno:
            raise NotFoundError("El diseño solicitado no existe.", "DISENO_NO_ENCONTRADO")

        if diseno.autor_id != actor.id:
            raise ForbiddenError(
                mensaje=RN01_MENSAJE,
                codigo="AUTORIA_SIN_CONSENTIMIENTO",
                campo="autor_id",
            )

        consent = self.repo.get_consent_by_id(diseno.id, consentimiento_id)
        if not consent:
            raise NotFoundError("El consentimiento solicitado no existe.", "CONSENTIMIENTO_NO_ENCONTRADO")

        if consent.activo:
            consent.activo = False
            consent.revocado_en = timezone.now()
            self.repo.save_consent(consent)
    def list_categorias(self) -> list[dict]:
        return [serialize_categoria(c) for c in self.repo.list_categorias()]

    @transaction.atomic
    def update_categoria_precio(self, categoria_id: int, dto: UpdateCategoriaPrecioDTO) -> dict:
        categoria = self.repo.get_categoria_by_id(categoria_id)
        if not categoria:
            raise NotFoundError("La categoría de producto no existe.", "CATEGORIA_NO_ENCONTRADA", "categoria_id")
        categoria.precio_unitario = dto.precio_unitario
        updated = self.repo.save_categoria(categoria)
        return serialize_categoria(updated)