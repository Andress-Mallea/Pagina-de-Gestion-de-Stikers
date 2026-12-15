from decimal import Decimal
from uuid import uuid4

from app.common.auth import AuthUser
from app.common.django_client import DjangoInventoryClient
from app.common.errors import BusinessRuleError, ConflictError, NotFoundError, ValidationError, ForbiddenError
from app.common.pagination import PaginationParams, build_paginated_response
from app.dtos.venta_dto import (
    AnularVentaDTO,
    CreateVentaDTO,
    VentaFilterDTO,
    serialize_venta,
    serialize_comprobante_cliente
)
from app.models import Venta, VentaItem
from app.repositories.venta_repository import VentaRepository
from app.rules_config import CATEGORIA_ARTE_GRANDE, FERIA_ESTADOS_PERMITE_ANULACION
from app.services.feria_state import FeriaStateMachine
from app.services.pricing_strategy import PricingItemSpec, resolve_pricing_strategy


class VentaService:
    """Casos de uso del POS rápido (RN-03, RN-05, RN-06) y anulaciones/cambios (RN-04)."""

    def __init__(
        self,
        repo: VentaRepository | None = None,
        inventory_client: DjangoInventoryClient | None = None,
    ) -> None:
        self.repo = repo or VentaRepository()
        self.inventory_client = inventory_client

    def _get_inventory_client(self) -> DjangoInventoryClient:
        if self.inventory_client is None:
            raise RuntimeError("DjangoInventoryClient no inyectado en VentaService.")
        return self.inventory_client

    def _compensate_stock(self, movements: list[tuple[str, int, int]]) -> None:
        """Revierte movimientos internos en Django si la transacción local falla."""
        client = self._get_inventory_client()
        for rollback_op, diseno_id, cantidad in reversed(movements):
            try:
                client.apply_stock_movement(rollback_op, diseno_id, cantidad)
            except Exception:
                pass

    def list_ventas(
        self,
        feria_id: int,
        filters: VentaFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        if not self.repo.get_feria_by_id(feria_id):
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA", "feria_id")

        ventas, total = self.repo.list_ventas_paginated(feria_id, filters, pagination)
        cat_ids = {item.categoria_id for v in ventas for item in v.items}
        categorias_map = self.repo.get_categorias_by_ids(cat_ids)

        return build_paginated_response(
            ventas,
            total,
            pagination,
            lambda v: serialize_venta(v, categorias_map),
        )

    def create_venta(self, feria_id: int, dto: CreateVentaDTO, actor: AuthUser) -> dict:
        feria = self.repo.get_feria_by_id(feria_id)
        if not feria:
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA", "feria_id")

        # RN-03: solo permite registrar ventas en EN_CURSO o VENTAS_CERRADAS
        FeriaStateMachine.assert_allows_sales(feria.estado)

        if dto.cliente_id is not None and not self.repo.usuario_exists(dto.cliente_id):
            raise NotFoundError("El cliente indicado no existe.", "CLIENTE_NO_ENCONTRADO", "cliente_id")

        cat_ids = {item.categoria_id for item in dto.items}
        categorias_map = self.repo.get_categorias_by_ids(cat_ids)
        missing_cats = cat_ids - set(categorias_map.keys())
        if missing_cats:
            raise NotFoundError(
                "Una o más categorías de producto no existen.",
                "CATEGORIA_NO_ENCONTRADA",
                "categoria_id",
            )

        specs: list[PricingItemSpec] = []
        regalos_a_descontar: list[tuple[int, int]] = []

        for item in dto.items:
            cat = categorias_map[item.categoria_id]
            if item.sticker_regalo_diseno_id is not None:
                if cat.codigo != CATEGORIA_ARTE_GRANDE:
                    raise ValidationError(
                        mensaje="El sticker promocional de regalo solo aplica a la categoría ARTE_GRANDE.",
                        codigo="STICKER_REGALO_SOLO_ARTE_GRANDE",
                        campo="sticker_regalo_diseno_id",
                    )
                regalos_a_descontar.append((item.sticker_regalo_diseno_id, item.cantidad))

            specs.append(
                PricingItemSpec(
                    categoria_id=cat.id,
                    categoria_codigo=cat.codigo,
                    precio_unitario=cat.precio_unitario,
                    aplica_promo_5x15=cat.aplica_promo_5x15,
                    cantidad=item.cantidad,
                    diseno_regalo_id=item.sticker_regalo_diseno_id,
                )
            )

        # RN-05: cálculo total en servidor con Strategy (5xBs15 sin paquetes)
        strategy = resolve_pricing_strategy(dto.modo_promo_optimizado)
        pricing = strategy.calculate(specs)

        if dto.monto_recibido < pricing.total:
            raise BusinessRuleError(
                mensaje="El monto recibido es insuficiente para cubrir el total de la venta.",
                codigo="MONTO_RECIBIDO_INSUFICIENTE",
                campo="monto_recibido",
            )

        vuelto = (dto.monto_recibido - pricing.total).quantize(Decimal("0.01"))

        # RN-06: descuento atómico de stickers promocionales en Django antes de confirmar venta
        compensaciones: list[tuple[str, int, int]] = []
        if regalos_a_descontar:
            inv_client = self._get_inventory_client()
            try:
                for diseno_id, cantidad in regalos_a_descontar:
                    inv_client.apply_stock_movement("DESCONTAR_REGALO", diseno_id, cantidad)
                    compensaciones.append(("REINGRESAR", diseno_id, cantidad))
            except Exception:
                self._compensate_stock(compensaciones)
                raise

        codigo_comprobante = f"F{feria.id}-{uuid4().hex[:8].upper()}"
        venta = Venta(
            codigo_comprobante=codigo_comprobante,
            feria_id=feria.id,
            cajero_id=actor.id,
            cliente_id=dto.cliente_id,
            subtotal=pricing.subtotal,
            descuento_promo=pricing.descuento_promo,
            total=pricing.total,
            monto_recibido=dto.monto_recibido,
            vuelto=vuelto,
            estado="ACTIVA",
        )
        for linea in pricing.lineas:
            venta.items.append(
                VentaItem(
                    categoria_id=linea.categoria_id,
                    diseno_regalo_id=linea.diseno_regalo_id,
                    cantidad=linea.cantidad,
                    precio_unitario=linea.precio_unitario,
                    subtotal_linea=linea.subtotal_linea,
                )
            )

        try:
            self.repo.add(venta)
            self.repo.commit()
        except Exception:
            self.repo.rollback()
            if compensaciones:
                self._compensate_stock(compensaciones)
            raise

        payload = serialize_venta(venta, categorias_map)
        payload["bloques_promo_aplicados"] = pricing.bloques_promo_aplicados
        payload["modo_promo_optimizado"] = pricing.modo_optimizado
        return payload

    def anular_o_cambiar_venta(self, venta_id: int, dto: AnularVentaDTO, actor: AuthUser) -> dict:
        found = self.repo.get_venta_with_feria(venta_id)
        if not found:
            raise NotFoundError("La venta solicitada no existe.", "VENTA_NO_ENCONTRADA")
        venta, feria = found

        # RN-04: solo permite anular o cambiar mientras la feria está EN_CURSO
        FeriaStateMachine.assert_allows_cancellation(feria.estado)

        if venta.estado != "ACTIVA":
            raise ConflictError(
                mensaje="Esta venta ya fue anulada o cambiada anteriormente.",
                codigo="VENTA_YA_PROCESADA",
                campo="estado",
            )

        # Ajuste de stock para stickers promocionales asociados (reingreso o reemplazo)
        regalo_items = [item for item in venta.items if item.diseno_regalo_id is not None]
        compensaciones: list[tuple[str, int, int]] = []

        if regalo_items:
            inv_client = self._get_inventory_client()
            try:
                if dto.tipo == "ANULACION" and dto.motivo == "ARREPENTIMIENTO":
                    for item in regalo_items:
                        inv_client.apply_stock_movement("REINGRESAR", item.diseno_regalo_id, item.cantidad)
                        compensaciones.append(("DESCONTAR_REGALO", item.diseno_regalo_id, item.cantidad))
                elif dto.tipo == "CAMBIO" and dto.motivo == "DANIO":
                    for item in regalo_items:
                        inv_client.apply_stock_movement("DESCONTAR_REGALO", item.diseno_regalo_id, item.cantidad)
                        compensaciones.append(("REINGRESAR", item.diseno_regalo_id, item.cantidad))
            except Exception:
                self._compensate_stock(compensaciones)
                raise

        venta.estado = "ANULADA" if dto.tipo == "ANULACION" else "CAMBIADA"
        venta.motivo_anulacion = dto.motivo
        venta.anulada_por_id = actor.id

        try:
            self.repo.commit()
        except Exception:
            self.repo.rollback()
            if compensaciones:
                self._compensate_stock(compensaciones)
            raise

        cat_ids = {item.categoria_id for item in venta.items}
        categorias_map = self.repo.get_categorias_by_ids(cat_ids)
        return serialize_venta(venta, categorias_map)
    def list_mis_comprobantes(self, actor: AuthUser, pagination: PaginationParams) -> dict:
        rows, total = self.repo.list_comprobantes_by_cliente(actor.id, pagination)
        cat_ids = {item.categoria_id for venta, _feria in rows for item in venta.items}
        categorias_map = self.repo.get_categorias_by_ids(cat_ids)

        return build_paginated_response(
            rows,
            total,
            pagination,
            lambda row: serialize_comprobante_cliente(
                row[0],
                row[1],
                categorias_map,
                puede_devolver=(row[1].estado in FERIA_ESTADOS_PERMITE_ANULACION and row[0].estado == "ACTIVA"),
            ),
        )

    def get_mi_comprobante(self, venta_id: int, actor: AuthUser) -> dict:
        found = self.repo.get_venta_with_feria(venta_id)
        if not found:
            raise NotFoundError("El comprobante solicitado no existe.", "VENTA_NO_ENCONTRADA")
        venta, feria = found

        # RN-14: bloquea acceso a comprobantes de otro cliente o ventas anónimas
        if venta.cliente_id != actor.id:
            raise ForbiddenError(
                mensaje="No tienes permiso para ver o modificar recursos de otro cliente ni datos internos del negocio.",
                codigo="ACCESO_PRIVADO_DENEGADO",
                campo=None,
            )

        cat_ids = {item.categoria_id for item in venta.items}
        categorias_map = self.repo.get_categorias_by_ids(cat_ids)
        return serialize_comprobante_cliente(
            venta,
            feria,
            categorias_map,
            puede_devolver=(feria.estado in FERIA_ESTADOS_PERMITE_ANULACION and venta.estado == "ACTIVA"),
        )