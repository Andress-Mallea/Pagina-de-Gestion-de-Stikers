from typing import Optional

from django.db import transaction

from apps.produccion.dtos import (
    CreateLoteImpresionDTO,
    CreatePedidoProveedorDTO,
    LoteImpresionFilterDTO,
    PedidoProveedorFilterDTO,
    serialize_alerta_stock,
    serialize_lote_impresion,
    serialize_pedido_proveedor,
)
from apps.produccion.repositories import ProduccionRepository
from common.auth import AuthUser
from common.errors import BusinessRuleError, NotFoundError
from common.pagination import PaginationParams, build_paginated_response
from common.rules_config import LOTES_LIMITES, PLAZO_PROVEEDOR_DIAS

RN02_MENSAJE = "El pedido incumple el plazo mínimo previo a la feria para esta categoría."
RN07_MENSAJE = "La cantidad del lote excede el máximo permitido para esta categoría."


class ProduccionService:
    """Casos de uso de producción: pedidos a proveedor (RN-02), lotes y alertas (RN-07)."""

    def __init__(self, repo: ProduccionRepository | None = None) -> None:
        self.repo = repo or ProduccionRepository()

    def list_pedidos_proveedor(
        self,
        filters: PedidoProveedorFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        items, total = self.repo.list_pedidos_proveedor(filters, pagination)
        return build_paginated_response(items, total, pagination, serialize_pedido_proveedor)

    @transaction.atomic
    def create_pedido_proveedor(self, dto: CreatePedidoProveedorDTO, actor: AuthUser) -> dict:
        feria = self.repo.get_feria_ref(dto.feria_id)
        if not feria:
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA", "feria_id")

        categoria = self.repo.get_categoria_by_id(dto.categoria_id)
        if not categoria:
            raise NotFoundError(
                "La categoría de producto no existe.",
                "CATEGORIA_NO_ENCONTRADA",
                "categoria_id",
            )

        # RN-02: solo categorías configuradas con proveedor y respetando plazo mínimo previo a la feria
        plazo_minimo = PLAZO_PROVEEDOR_DIAS.get(categoria.codigo)
        if plazo_minimo is None:
            raise BusinessRuleError(
                mensaje="Esta categoría se produce internamente y no admite pedidos a proveedor.",
                codigo="CATEGORIA_NO_PROVEEDOR",
                campo="categoria_id",
            )

        dias_anticipacion = (feria.fecha_inicio - dto.fecha_pedido).days
        if dias_anticipacion < plazo_minimo:
            raise BusinessRuleError(
                mensaje=RN02_MENSAJE,
                codigo="PLAZO_PROVEEDOR_VENCIDO",
                campo="fecha_pedido",
            )

        pedido = self.repo.create_pedido_proveedor(
            feria_id=feria.id,
            categoria=categoria,
            productor_id=actor.id,
            cantidad=dto.cantidad,
            fecha_pedido=dto.fecha_pedido,
        )
        return serialize_pedido_proveedor(pedido, feria_ref=feria)

    def list_lotes_impresion(
        self,
        filters: LoteImpresionFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        items, total = self.repo.list_lotes_impresion(filters, pagination)
        return build_paginated_response(items, total, pagination, serialize_lote_impresion)

    @transaction.atomic
    def create_lote_impresion(self, dto: CreateLoteImpresionDTO, actor: AuthUser) -> dict:
        diseno = self.repo.get_diseno_for_update(dto.diseno_id)
        if not diseno:
            raise NotFoundError("El diseño solicitado no existe o está inactivo.", "DISENO_NO_ENCONTRADO", "diseno_id")

        # RN-07: validar tope máximo del lote según tipo_demanda (REGULAR <= 9, FAVORITO <= 30)
        limites = LOTES_LIMITES[diseno.tipo_demanda]
        if dto.cantidad > limites["max_lote"]:
            raise BusinessRuleError(
                mensaje=RN07_MENSAJE,
                codigo="LOTE_FUERA_DE_LIMITE",
                campo="cantidad",
            )

        diseno.stock_actual += dto.cantidad
        self.repo.save_diseno_stock(diseno)

        lote = self.repo.create_lote_impresion(
            diseno=diseno,
            productor_id=actor.id,
            cantidad=dto.cantidad,
            fecha_lote=dto.fecha_lote,
        )
        return serialize_lote_impresion(lote)

    def list_alertas_stock(
        self,
        *,
        categoria_id: Optional[int],
        tipo_demanda: Optional[str],
        pagination: PaginationParams,
    ) -> dict:
        items, total = self.repo.list_alertas_stock(
            categoria_id=categoria_id,
            tipo_demanda=tipo_demanda,
            pagination=pagination,
        )
        return build_paginated_response(items, total, pagination, serialize_alerta_stock)