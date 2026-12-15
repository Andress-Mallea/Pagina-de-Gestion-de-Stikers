from typing import Optional

from django.db import transaction

from apps.inventario.dtos import (
    ConteoFilterDTO,
    CreateConteoFeriaDTO,
    CreateMermaDTO,
    InternalStockMovementDTO,
    MermaFilterDTO,
    UpdateConteoFeriaDTO,
    serialize_conteo,
    serialize_merma,
)
from apps.inventario.repositories import InventarioRepository
from apps.inventario.strategies import resolve_merma_strategy
from common.auth import AuthUser
from common.errors import BusinessRuleError, ConflictError, NotFoundError
from common.pagination import PaginationParams, build_paginated_response

RN13_MENSAJE = "El conteo final no puede superar el stock inicial más las reimpresiones."


class InventarioService:
    """Casos de uso de inventario: conteos (RN-13), mermas (RN-11) y movimientos internos."""

    def __init__(self, repo: InventarioRepository | None = None) -> None:
        self.repo = repo or InventarioRepository()

    @staticmethod
    def _validate_conteo_integridad(
        cantidad_inicial: int,
        reimpresiones_intermedias: int,
        cantidad_final: Optional[int],
    ) -> None:
        """RN-13: stock_final <= stock_inicial + reimpresiones_intermedias."""
        if cantidad_final is not None and cantidad_final > (cantidad_inicial + reimpresiones_intermedias):
            raise BusinessRuleError(
                mensaje=RN13_MENSAJE,
                codigo="CONTEO_FINAL_EXCEDE_INICIAL",
                campo="cantidad_final",
            )

    def list_conteos(
        self,
        feria_id: int,
        filters: ConteoFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        if not self.repo.feria_exists(feria_id):
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA", "feria_id")
        items, total = self.repo.list_conteos(feria_id, filters, pagination)
        return build_paginated_response(items, total, pagination, serialize_conteo)

    @transaction.atomic
    def create_conteo(
        self,
        feria_id: int,
        dto: CreateConteoFeriaDTO,
        actor: AuthUser,
    ) -> dict:
        if not self.repo.feria_exists(feria_id):
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA", "feria_id")

        diseno = self.repo.get_diseno_by_id(dto.diseno_id)
        if not diseno:
            raise NotFoundError("El diseño solicitado no existe o está inactivo.", "DISENO_NO_ENCONTRADO", "diseno_id")

        if self.repo.get_conteo_by_feria_and_diseno(feria_id, dto.diseno_id):
            raise ConflictError(
                mensaje="Ya existe un conteo registrado para este diseño en esta feria.",
                codigo="CONTEO_DUPLICADO",
                campo="diseno_id",
            )

        self._validate_conteo_integridad(
            dto.cantidad_inicial,
            dto.reimpresiones_intermedias,
            dto.cantidad_final,
        )

        conteo = self.repo.create_conteo(
            feria_id=feria_id,
            diseno=diseno,
            gestor_id=actor.id,
            cantidad_inicial=dto.cantidad_inicial,
            reimpresiones_intermedias=dto.reimpresiones_intermedias,
            cantidad_final=dto.cantidad_final,
        )
        return serialize_conteo(conteo)

    @transaction.atomic
    def update_conteo(
        self,
        feria_id: int,
        conteo_id: int,
        dto: UpdateConteoFeriaDTO,
    ) -> dict:
        conteo = self.repo.get_conteo_by_id(feria_id, conteo_id)
        if not conteo:
            raise NotFoundError("El conteo solicitado no existe para esta feria.", "CONTEO_NO_ENCONTRADO")

        nuevas_reimpresiones = (
            dto.reimpresiones_intermedias
            if dto.reimpresiones_intermedias is not None
            else conteo.reimpresiones_intermedias
        )
        nueva_final = dto.cantidad_final if dto.cantidad_final is not None else conteo.cantidad_final

        self._validate_conteo_integridad(
            conteo.cantidad_inicial,
            nuevas_reimpresiones,
            nueva_final,
        )

        conteo.reimpresiones_intermedias = nuevas_reimpresiones
        conteo.cantidad_final = nueva_final
        updated = self.repo.save_conteo(conteo)
        return serialize_conteo(updated)

    def list_mermas(self, filters: MermaFilterDTO, pagination: PaginationParams) -> dict:
        items, total = self.repo.list_mermas(filters, pagination)
        return build_paginated_response(items, total, pagination, serialize_merma)

    @transaction.atomic
    def create_merma(self, dto: CreateMermaDTO, actor: AuthUser) -> dict:
        diseno = self.repo.get_diseno_for_update(dto.diseno_id)
        if not diseno:
            raise NotFoundError("El diseño solicitado no existe o está inactivo.", "DISENO_NO_ENCONTRADO", "diseno_id")

        # RN-11: delega la evaluación a la Strategy de la categoría correspondiente
        strategy = resolve_merma_strategy(diseno.categoria.codigo)
        evaluacion = strategy.evaluar(
            tipo_resolucion=dto.tipo_resolucion,
            precio_unitario=diseno.categoria.precio_unitario,
            descuento_porcentaje=dto.descuento_porcentaje,
        )

        stock_disponible = diseno.stock_actual - diseno.stock_reservado
        if stock_disponible < dto.cantidad:
            raise BusinessRuleError(
                mensaje="No hay suficiente stock disponible (no reservado) para registrar esta merma.",
                codigo="STOCK_INSUFICIENTE",
                campo="cantidad",
            )

        diseno.stock_actual -= dto.cantidad
        self.repo.save_diseno_stock(diseno)

        merma = self.repo.create_merma(
            diseno=diseno,
            gestor_id=actor.id,
            cantidad=dto.cantidad,
            tipo_resolucion=evaluacion.tipo_resolucion,
            descuento_porcentaje=evaluacion.descuento_porcentaje,
            precio_liquidacion=evaluacion.precio_liquidacion,
        )
        return serialize_merma(merma)

    @transaction.atomic
    def apply_internal_stock_movement(self, dto: InternalStockMovementDTO) -> dict:
        """
        Endpoint atómico consumido exclusivamente por Flask (RN-04, RN-06, RN-10).
        Mantiene a Django como dueño exclusivo de escritura sobre `core.disenos`.
        """
        diseno = self.repo.get_diseno_for_update(dto.diseno_id)
        if not diseno:
            raise NotFoundError("El diseño solicitado no existe o está inactivo.", "DISENO_NO_ENCONTRADO", "diseno_id")

        disponible = diseno.stock_actual - diseno.stock_reservado

        if dto.operacion == "DESCONTAR_REGALO":
            if disponible < dto.cantidad:
                raise BusinessRuleError(
                    mensaje="No hay stock disponible del sticker promocional asociado a este arte grande.",
                    codigo="STOCK_REGALO_INSUFICIENTE",
                    campo="sticker_regalo_id",
                )
            diseno.stock_actual -= dto.cantidad

        elif dto.operacion == "BLOQUEAR_RESERVA":
            if disponible < dto.cantidad:
                if diseno.stock_reservado > 0:
                    raise BusinessRuleError(
                        mensaje="La unidad está apartada por una reserva vigente.",
                        codigo="STOCK_BLOQUEADO_RESERVA",
                        campo="producto_id",
                    )
                raise BusinessRuleError(
                    mensaje="No hay stock disponible para reservar este producto.",
                    codigo="STOCK_INSUFICIENTE",
                    campo="producto_id",
                )
            diseno.stock_reservado += dto.cantidad

        elif dto.operacion == "LIBERAR_RESERVA":
            if diseno.stock_reservado < dto.cantidad:
                raise BusinessRuleError(
                    mensaje="No hay suficiente stock reservado para liberar la cantidad solicitada.",
                    codigo="STOCK_RESERVADO_INSUFICIENTE",
                    campo="cantidad",
                )
            diseno.stock_reservado -= dto.cantidad

        elif dto.operacion == "ENTREGAR_RESERVA":
            if diseno.stock_reservado < dto.cantidad or diseno.stock_actual < dto.cantidad:
                raise BusinessRuleError(
                    mensaje="Stock reservado o actual insuficiente para entregar la reserva.",
                    codigo="STOCK_RESERVADO_INSUFICIENTE",
                    campo="cantidad",
                )
            diseno.stock_reservado -= dto.cantidad
            diseno.stock_actual -= dto.cantidad

        elif dto.operacion == "REINGRESAR":
            diseno.stock_actual += dto.cantidad

        self.repo.save_diseno_stock(diseno)
        return {
            "diseno_id": diseno.id,
            "operacion": dto.operacion,
            "cantidad": dto.cantidad,
            "stock_actual": diseno.stock_actual,
            "stock_reservado": diseno.stock_reservado,
            "stock_disponible": diseno.stock_actual - diseno.stock_reservado,
        }