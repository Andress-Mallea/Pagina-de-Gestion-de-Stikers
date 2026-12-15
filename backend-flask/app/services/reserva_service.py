from datetime import datetime, timedelta, timezone
from typing import Callable

from app.common.auth import AuthUser
from app.common.django_client import DjangoInventoryClient
from app.common.errors import (
    BusinessRuleError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from app.common.pagination import PaginationParams, build_paginated_response
from app.dtos.reserva_dto import CreateReservaDTO, ReservaFilterDTO, serialize_reserva
from app.models import Reserva
from app.repositories.reserva_repository import ReservaRepository
from app.rules_config import RESERVA_IMPAGA_TTL_MINUTOS

RN14_MENSAJE = (
    "No tienes permiso para ver o modificar recursos de otro cliente ni datos internos del negocio."
)


class ReservaService:
    """Casos de uso de reservas (RN-10) y propiedad del cliente (RN-14)."""

    def __init__(
        self,
        repo: ReservaRepository | None = None,
        inventory_client: DjangoInventoryClient | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.repo = repo or ReservaRepository()
        self.inventory_client = inventory_client
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def _get_inventory_client(self) -> DjangoInventoryClient:
        if self.inventory_client is None:
            raise RuntimeError("DjangoInventoryClient no inyectado en ReservaService.")
        return self.inventory_client

    def list_reservas_feria(
        self,
        feria_id: int,
        filters: ReservaFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        if not self.repo.get_feria_by_id(feria_id):
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA", "feria_id")

        rows, total = self.repo.list_reservas_paginated(filters, pagination, feria_id=feria_id)
        return build_paginated_response(
            rows,
            total,
            pagination,
            lambda row: serialize_reserva(row[0], feria=row[1], diseno_titulo=row[2]),
        )

    def list_mis_reservas(
        self,
        actor: AuthUser,
        filters: ReservaFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        rows, total = self.repo.list_reservas_paginated(filters, pagination, cliente_id=actor.id)
        return build_paginated_response(
            rows,
            total,
            pagination,
            lambda row: serialize_reserva(row[0], feria=row[1], diseno_titulo=row[2]),
        )

    def get_mi_reserva(self, reserva_id: int, actor: AuthUser) -> dict:
        detail = self.repo.get_reserva_detail(reserva_id)
        if not detail:
            raise NotFoundError("La reserva solicitada no existe.", "RESERVA_NO_ENCONTRADA")
        reserva, feria, titulo = detail

        # RN-14: el cliente solo puede ver sus propias reservas
        if reserva.cliente_id != actor.id:
            raise ForbiddenError(
                mensaje=RN14_MENSAJE,
                codigo="ACCESO_PRIVADO_DENEGADO",
                campo=None,
            )
        return serialize_reserva(reserva, feria=feria, diseno_titulo=titulo)

    def create_reserva(self, feria_id: int, dto: CreateReservaDTO, actor: AuthUser) -> dict:
        feria = self.repo.get_feria_by_id(feria_id)
        if not feria:
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA", "feria_id")

        if feria.estado == "LIQUIDADA":
            raise BusinessRuleError(
                mensaje="No se pueden crear reservas en una feria ya liquidada.",
                codigo="TRANSICION_FERIA_INVALIDA",
                campo="estado",
            )

        diseno_titulo = self.repo.get_diseno_titulo(dto.diseno_id)
        if diseno_titulo is None:
            raise NotFoundError("El diseño solicitado no existe.", "DISENO_NO_ENCONTRADO", "diseno_id")

        if actor.rol == "CLIENTE":
            cliente_id = actor.id
            nombre_cliente = self.repo.get_usuario_nombre(actor.id) or actor.email
        else:
            cliente_id = dto.cliente_id
            nombre_cliente = dto.nombre_cliente

            if cliente_id is None and not nombre_cliente:
                raise ValidationError(
                    "Debes indicar nombre_cliente (o cliente_id) al registrar una reserva desde el stand.",
                    "CLIENTE_REQUERIDO",
                    "nombre_cliente",
                )

            if cliente_id is not None:
                nombre_usuario = self.repo.get_usuario_nombre(cliente_id)
                if nombre_usuario is None:
                    raise NotFoundError(
                        "El cliente indicado no existe.",
                        "CLIENTE_NO_ENCONTRADO",
                        "cliente_id",
                    )
                if not nombre_cliente:
                    nombre_cliente = nombre_usuario

        # RN-10: PAGADA bloquea sin vencimiento; SIN_PAGAR vence en TTL con tope en cierre_dia_1
        expira_en = None
        if dto.tipo_pago == "SIN_PAGAR":
            ahora = self.clock()
            cierre = feria.cierre_dia_1
            if cierre.tzinfo is None:
                cierre = cierre.replace(tzinfo=timezone.utc)
            if ahora >= cierre:
                raise BusinessRuleError(
                    mensaje="No se admiten reservas sin pagar después del cierre del Día 1 de la feria.",
                    codigo="RESERVA_IMPAGA_FUERA_DE_PLAZO",
                    campo="tipo_pago",
                )
            ttl_limite = ahora + timedelta(minutes=RESERVA_IMPAGA_TTL_MINUTOS)
            expira_en = min(ttl_limite, cierre)

        # Bloqueo atómico de stock en Django (dueño exclusivo de core.disenos)
        inv_client = self._get_inventory_client()
        inv_client.apply_stock_movement("BLOQUEAR_RESERVA", dto.diseno_id, dto.cantidad)

        reserva = Reserva(
            feria_id=feria.id,
            cliente_id=cliente_id,
            nombre_cliente=nombre_cliente,
            diseno_id=dto.diseno_id,
            cantidad=dto.cantidad,
            tipo_pago=dto.tipo_pago,
            estado="ACTIVA",
            expira_en=expira_en,
        )

        try:
            self.repo.add(reserva)
            self.repo.commit()
        except Exception:
            self.repo.rollback()
            try:
                inv_client.apply_stock_movement("LIBERAR_RESERVA", dto.diseno_id, dto.cantidad)
            except Exception:
                pass
            raise

        return serialize_reserva(reserva, feria=feria, diseno_titulo=diseno_titulo)

    def liberar_expiradas(self) -> dict:
        """RN-10: marca EXPIRADA las reservas SIN_PAGAR vencidas y libera su stock en Django."""
        ahora = self.clock()
        vencidas = self.repo.list_unpaid_expired(ahora)
        inv_client = self._get_inventory_client()

        liberadas_ids: list[int] = []
        unidades_liberadas = 0

        for reserva in vencidas:
            inv_client.apply_stock_movement("LIBERAR_RESERVA", reserva.diseno_id, reserva.cantidad)
            reserva.estado = "EXPIRADA"
            try:
                self.repo.commit()
            except Exception:
                self.repo.rollback()
                try:
                    inv_client.apply_stock_movement("BLOQUEAR_RESERVA", reserva.diseno_id, reserva.cantidad)
                except Exception:
                    pass
                raise
            liberadas_ids.append(reserva.id)
            unidades_liberadas += reserva.cantidad

        return {
            "reservas_expiradas": len(liberadas_ids),
            "unidades_liberadas": unidades_liberadas,
            "ids": liberadas_ids,
        }

    def entregar_reserva(self, reserva_id: int) -> dict:
        detail = self.repo.get_reserva_detail(reserva_id)
        if not detail:
            raise NotFoundError("La reserva solicitada no existe.", "RESERVA_NO_ENCONTRADA")
        reserva, feria, titulo = detail

        if reserva.estado != "ACTIVA":
            raise ConflictError(
                mensaje="Solo se pueden entregar reservas en estado ACTIVA.",
                codigo="RESERVA_NO_ACTIVA",
                campo="estado",
            )

        inv_client = self._get_inventory_client()
        inv_client.apply_stock_movement("ENTREGAR_RESERVA", reserva.diseno_id, reserva.cantidad)
        reserva.estado = "ENTREGADA"
        self.repo.commit()
        return serialize_reserva(reserva, feria=feria, diseno_titulo=titulo)

    def cancelar_reserva(self, reserva_id: int, actor: AuthUser) -> dict:
        detail = self.repo.get_reserva_detail(reserva_id)
        if not detail:
            raise NotFoundError("La reserva solicitada no existe.", "RESERVA_NO_ENCONTRADA")
        reserva, feria, titulo = detail

        # RN-14: un cliente solo puede cancelar sus propias reservas
        if actor.rol == "CLIENTE" and reserva.cliente_id != actor.id:
            raise ForbiddenError(
                mensaje=RN14_MENSAJE,
                codigo="ACCESO_PRIVADO_DENEGADO",
                campo=None,
            )

        if reserva.estado != "ACTIVA":
            raise ConflictError(
                mensaje="Solo se pueden cancelar reservas en estado ACTIVA.",
                codigo="RESERVA_NO_ACTIVA",
                campo="estado",
            )

        inv_client = self._get_inventory_client()
        inv_client.apply_stock_movement("LIBERAR_RESERVA", reserva.diseno_id, reserva.cantidad)
        reserva.estado = "CANCELADA"
        self.repo.commit()
        return serialize_reserva(reserva, feria=feria, diseno_titulo=titulo)