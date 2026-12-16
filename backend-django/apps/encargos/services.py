from django.db import transaction

from apps.encargos.dtos import (
    CreateEncargoDTO,
    EncargoFilterDTO,
    ResolverEncargoDTO,
    serialize_encargo,
)
from apps.encargos.models import Encargo
from apps.encargos.repositories import EncargoRepository
from common.auth import AuthUser
from common.errors import BusinessRuleError, ConflictError, ForbiddenError, NotFoundError
from common.pagination import PaginationParams, build_paginated_response
from common.rules_config import ETIQUETAS_CONTENIDO_PROHIBIDAS

RN12_MENSAJE = "El encargo infringe las restricciones del artista (NSFW, impúdico o violento)."
RN14_MENSAJE = "No tienes permiso para ver o modificar recursos de otro cliente ni datos internos del negocio."


class EncargoService:
    """Casos de uso de encargos personalizados (RN-12 y RN-14)."""

    def __init__(self, repo: EncargoRepository | None = None) -> None:
        self.repo = repo or EncargoRepository()

    @staticmethod
    def _validate_contenido(etiqueta_contenido: str) -> None:
        """RN-12: rechaza etiquetas prohibidas parametrizadas en rules_config.py."""
        if etiqueta_contenido in ETIQUETAS_CONTENIDO_PROHIBIDAS:
            raise BusinessRuleError(
                mensaje=RN12_MENSAJE,
                codigo="CONTENIDO_NO_APTO",
                campo="etiqueta_contenido",
            )

    def list_mis_encargos(
        self,
        actor: AuthUser,
        filters: EncargoFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        items, total = self.repo.list_encargos(filters, pagination, cliente_id=actor.id)
        return build_paginated_response(
            items,
            total,
            pagination,
            lambda e: serialize_encargo(e, include_cliente_email=False),
        )

    def get_mi_encargo(self, encargo_id: int, actor: AuthUser) -> dict:
        encargo = self.repo.get_encargo_by_id(encargo_id)
        if not encargo:
            raise NotFoundError("El encargo solicitado no existe.", "ENCARGO_NO_ENCONTRADO")

        # RN-14: ningún cliente puede consultar encargos ajenos
        if encargo.cliente_id != actor.id:
            raise ForbiddenError(
                mensaje=RN14_MENSAJE,
                codigo="ACCESO_PRIVADO_DENEGADO",
                campo=None,
            )
        return serialize_encargo(encargo, include_cliente_email=False)

    def list_encargos_internos(
        self,
        filters: EncargoFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        items, total = self.repo.list_encargos(filters, pagination)
        return build_paginated_response(
            items,
            total,
            pagination,
            lambda e: serialize_encargo(e, include_cliente_email=True),
        )

    @transaction.atomic
    def create_encargo(self, dto: CreateEncargoDTO, actor: AuthUser) -> dict:
        # RN-12: filtro de contenido siempre activo
        self._validate_contenido(dto.etiqueta_contenido)

        diseno = None
        if dto.diseno_id is not None:
            diseno = self.repo.get_diseno_activo_by_id(dto.diseno_id)
            if not diseno:
                raise NotFoundError(
                    "El diseño seleccionado no existe o no está activo.",
                    "DISENO_NO_ENCONTRADO",
                    "diseno_id",
                )

        if dto.tipo_encargo == Encargo.TipoEncargo.EXISTENTE:
            if dto.descripcion:
                descripcion_final = (
                    f"{dto.descripcion} | Notas: {dto.notas}" if dto.notas else dto.descripcion
                )
            else:
                base = f"Encargo de diseño existente: {diseno.titulo} (x{dto.cantidad})"
                descripcion_final = f"{base}. Notas: {dto.notas}" if dto.notas else base
        else:
            partes = []
            if dto.titulo:
                partes.append(f"[{dto.titulo}]")
            partes.append(dto.descripcion)
            if dto.notas:
                partes.append(f"Notas: {dto.notas}")
            descripcion_final = " ".join(partes)

        # RN-14: cliente_id siempre desde el JWT autenticado
        encargo = self.repo.create_encargo(
            cliente_id=actor.id,
            tipo_encargo=dto.tipo_encargo,
            cantidad=dto.cantidad,
            descripcion=descripcion_final,
            etiqueta_contenido=dto.etiqueta_contenido,
            diseno_reservado_id=diseno.id if diseno else None,
        )
        return serialize_encargo(encargo, include_cliente_email=False)

    @transaction.atomic
    def resolver_encargo(self, encargo_id: int, dto: ResolverEncargoDTO, actor: AuthUser) -> dict:
        encargo = self.repo.get_encargo_for_update(encargo_id)
        if not encargo:
            raise NotFoundError("El encargo solicitado no existe.", "ENCARGO_NO_ENCONTRADO")

        if dto.estado in (Encargo.Estado.ACEPTADO, Encargo.Estado.RECHAZADO):
            if encargo.estado != Encargo.Estado.PENDIENTE:
                raise ConflictError(
                    mensaje="Solo se pueden aceptar o rechazar encargos en estado PENDIENTE.",
                    codigo="TRANSICION_ENCARGO_INVALIDA",
                    campo="estado",
                )

            if dto.estado == Encargo.Estado.ACEPTADO:
                self._validate_contenido(encargo.etiqueta_contenido)
                if encargo.diseno_reservado_id is not None:
                    diseno = self.repo.get_diseno_for_update(encargo.diseno_reservado_id)
                    if not diseno or not diseno.activo:
                        raise NotFoundError(
                            "El diseño asociado ya no está activo.",
                            "DISENO_NO_ENCONTRADO",
                            "diseno_id",
                        )
                    disponible = diseno.stock_actual - diseno.stock_reservado
                    if disponible < encargo.cantidad:
                        raise BusinessRuleError(
                            mensaje=(
                                f"Stock disponible insuficiente para reservar {encargo.cantidad} unidad(es) "
                                f"(disponible: {disponible})."
                            ),
                            codigo="STOCK_INSUFICIENTE",
                            campo="cantidad",
                        )
                    diseno.stock_reservado += encargo.cantidad
                    self.repo.save_diseno_stock(diseno)

        elif dto.estado == Encargo.Estado.ENTREGADO:
            if encargo.estado != Encargo.Estado.ACEPTADO:
                raise ConflictError(
                    mensaje="Solo se pueden marcar como entregados encargos previamente aceptados.",
                    codigo="TRANSICION_ENCARGO_INVALIDA",
                    campo="estado",
                )
            if encargo.diseno_reservado_id is not None:
                diseno = self.repo.get_diseno_for_update(encargo.diseno_reservado_id)
                if diseno:
                    if diseno.stock_actual < encargo.cantidad:
                        raise BusinessRuleError(
                            mensaje="Stock actual insuficiente para completar la entrega del encargo.",
                            codigo="STOCK_INSUFICIENTE",
                            campo="cantidad",
                        )
                    diseno.stock_actual -= encargo.cantidad
                    diseno.stock_reservado = max(diseno.stock_reservado - encargo.cantidad, 0)
                    self.repo.save_diseno_stock(diseno)

        encargo.estado = dto.estado
        encargo.productor_id = actor.id
        updated = self.repo.save_encargo(encargo)
        return serialize_encargo(updated, include_cliente_email=True)

    @transaction.atomic
    def cancelar_encargo(self, encargo_id: int, actor: AuthUser) -> dict:
        encargo = self.repo.get_encargo_for_update(encargo_id)
        if not encargo:
            raise NotFoundError("El encargo solicitado no existe.", "ENCARGO_NO_ENCONTRADO")

        # RN-14: el CLIENTE solo puede cancelar sus propios encargos
        if actor.rol == "CLIENTE" and encargo.cliente_id != actor.id:
            raise ForbiddenError(
                mensaje=RN14_MENSAJE,
                codigo="ACCESO_PRIVADO_DENEGADO",
                campo=None,
            )

        if encargo.estado not in (Encargo.Estado.PENDIENTE, Encargo.Estado.ACEPTADO):
            raise ConflictError(
                mensaje="Solo se pueden cancelar encargos en estado PENDIENTE o ACEPTADO.",
                codigo="ENCARGO_NO_CANCELABLE",
                campo="estado",
            )

        # Si estaba ACEPTADO con diseño vinculado, devuelve encargo.cantidad unidades reservadas
        if encargo.estado == Encargo.Estado.ACEPTADO and encargo.diseno_reservado_id is not None:
            diseno = self.repo.get_diseno_for_update(encargo.diseno_reservado_id)
            if diseno:
                diseno.stock_reservado = max(diseno.stock_reservado - encargo.cantidad, 0)
                self.repo.save_diseno_stock(diseno)

        encargo.estado = Encargo.Estado.CANCELADO
        updated = self.repo.save_encargo(encargo)
        return serialize_encargo(updated, include_cliente_email=(actor.rol != "CLIENTE"))