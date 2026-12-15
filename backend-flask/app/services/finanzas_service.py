from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from app.common.auth import AuthUser
from app.common.errors import BusinessRuleError, ConflictError, NotFoundError
from app.common.pagination import PaginationParams, build_paginated_response
from app.dtos.finanzas_dto import (
    CreateCierreCajaDTO,
    CreateGastoDTO,
    GastoFilterDTO,
    LiquidarFeriaDTO,
    serialize_cierre_caja,
    serialize_gasto,
    serialize_liquidacion,
    serialize_tipo_gasto,
)
from app.models import CierreCaja, GastoFeria, LiquidacionFeria
from app.repositories.finanzas_repository import FinanzasRepository
from app.rules_config import (
    ASIGNACION_HERMANO_ALTA_BS,
    ASIGNACION_HERMANO_BASE_BS,
    BONO_COMIDA_ESPECIAL_DEFAULT_BS,
    BONO_COMIDA_ESPECIAL_MAX_BS,
    BONO_COMIDA_ESPECIAL_MIN_BS,
    MARGEN_MINIMO_RENTABILIDAD,
    NUMERO_HERMANOS,
    TRAMO_VENTAS_ALTO_BS,
    TRAMO_VENTAS_MEDIO_BS,
)
from app.services.feria_state import FeriaStateMachine


@dataclass(frozen=True)
class CalculoLiquidacion:
    total_ventas: Decimal
    total_gastos: Decimal
    ganancia_neta: Decimal
    asignacion_por_hermano: Decimal
    bono_comida_especial: Decimal
    fondo_comun: Decimal
    porcentaje_margen: Decimal
    recomendada_volver: bool


def calcular_liquidacion_feria(
    total_ventas: Decimal,
    total_gastos: Decimal,
    bono_comida_solicitado: Optional[Decimal] = None,
) -> CalculoLiquidacion:
    """
    Motor puro y parametrizable de RN-08 (reparto por tramos con bono por cada hermano)
    y RN-09 (umbral de rentabilidad +20%). Sin dependencias HTTP ni de BD.
    """
    ventas = total_ventas.quantize(Decimal("0.01"))
    gastos = total_gastos.quantize(Decimal("0.01"))
    ganancia_neta = (ventas - gastos).quantize(Decimal("0.01"))

    # RN-08: evaluación estricta de los tres tramos de venta total
    if ventas > TRAMO_VENTAS_ALTO_BS:
        asignacion_hermano = ASIGNACION_HERMANO_ALTA_BS
        bono_hermano = Decimal("0.00")
    elif ventas > TRAMO_VENTAS_MEDIO_BS:
        asignacion_hermano = ASIGNACION_HERMANO_BASE_BS
        bono_hermano = (
            BONO_COMIDA_ESPECIAL_DEFAULT_BS
            if bono_comida_solicitado is None
            else bono_comida_solicitado.quantize(Decimal("0.01"))
        )
        if not (BONO_COMIDA_ESPECIAL_MIN_BS <= bono_hermano <= BONO_COMIDA_ESPECIAL_MAX_BS):
            raise BusinessRuleError(
                mensaje=(
                    f"El bono de comida especial por hermano debe estar entre "
                    f"Bs {BONO_COMIDA_ESPECIAL_MIN_BS} y Bs {BONO_COMIDA_ESPECIAL_MAX_BS}."
                ),
                codigo="BONO_COMIDA_FUERA_DE_RANGO",
                campo="bono_comida_especial",
            )
    else:
        asignacion_hermano = ASIGNACION_HERMANO_BASE_BS
        bono_hermano = Decimal("0.00")

    total_reparto_personal = ((asignacion_hermano + bono_hermano) * NUMERO_HERMANOS).quantize(Decimal("0.01"))
    fondo_comun = (ganancia_neta - total_reparto_personal).quantize(Decimal("0.01"))

    # RN-09: umbral estricto total_ventas > total_gastos * (1 + MARGEN_MINIMO_RENTABILIDAD)
    if gastos > Decimal("0.00"):
        porcentaje_margen = (((ventas - gastos) / gastos) * Decimal("100")).quantize(Decimal("0.01"))
        umbral_ventas = gastos * (Decimal("1.00") + MARGEN_MINIMO_RENTABILIDAD)
        recomendada_volver = ventas > umbral_ventas
    else:
        porcentaje_margen = Decimal("100.00") if ventas > Decimal("0.00") else Decimal("0.00")
        recomendada_volver = ventas > Decimal("0.00")

    return CalculoLiquidacion(
        total_ventas=ventas,
        total_gastos=gastos,
        ganancia_neta=ganancia_neta,
        asignacion_por_hermano=asignacion_hermano,
        bono_comida_especial=bono_hermano,
        fondo_comun=fondo_comun,
        porcentaje_margen=porcentaje_margen,
        recomendada_volver=recomendada_volver,
    )


class FinanzasService:
    """Casos de uso financieros de ferias (gastos, liquidación RN-08/RN-09 y cierre de caja)."""

    def __init__(self, repo: FinanzasRepository | None = None) -> None:
        self.repo = repo or FinanzasRepository()

    def list_tipos_gasto(self) -> list[dict]:
        return [serialize_tipo_gasto(t) for t in self.repo.list_tipos_gasto()]

    def list_gastos(
        self,
        feria_id: int,
        filters: GastoFilterDTO,
        pagination: PaginationParams,
    ) -> dict:
        if not self.repo.get_feria_by_id(feria_id):
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA")

        rows, total = self.repo.list_gastos_paginated(feria_id, filters, pagination)
        payload = build_paginated_response(
            rows,
            total,
            pagination,
            lambda row: serialize_gasto(row[0], row[1]),
        )
        payload["total_gastos_feria"] = str(self.repo.sum_gastos_feria(feria_id))
        return payload

    def create_gasto(self, feria_id: int, dto: CreateGastoDTO, actor: AuthUser) -> dict:
        feria = self.repo.get_feria_by_id(feria_id)
        if not feria:
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA")

        if feria.estado == "LIQUIDADA":
            raise BusinessRuleError(
                mensaje="No se pueden registrar nuevos gastos en una feria ya liquidada.",
                codigo="FERIA_YA_LIQUIDADA",
                campo="estado",
            )

        tipo_gasto = self.repo.get_tipo_gasto_by_id(dto.tipo_gasto_id)
        if not tipo_gasto:
            raise NotFoundError(
                "El rubro de gasto indicado no existe.",
                "TIPO_GASTO_NO_ENCONTRADO",
                "tipo_gasto_id",
            )

        gasto = GastoFeria(
            feria_id=feria.id,
            tipo_gasto_id=tipo_gasto.id,
            registrado_por_id=actor.id,
            monto=dto.monto,
            descripcion=dto.descripcion,
        )
        self.repo.add(gasto)
        self.repo.commit()
        return serialize_gasto(gasto, tipo_gasto)

    def liquidar_feria(self, feria_id: int, dto: LiquidarFeriaDTO, actor: AuthUser) -> dict:
        feria = self.repo.get_feria_by_id(feria_id)
        if not feria:
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA")

        if feria.estado == "LIQUIDADA" or self.repo.get_liquidacion_by_feria_id(feria.id):
            raise ConflictError(
                mensaje="Esta feria ya fue liquidada anteriormente.",
                codigo="FERIA_YA_LIQUIDADA",
                campo="feria_id",
            )

        # RN-03: solo se liquida desde VENTAS_CERRADAS -> LIQUIDADA
        FeriaStateMachine.validate_transition(feria.estado, "LIQUIDADA")

        ultimo_cierre = self.repo.get_ultimo_cierre_caja(feria_id)
        if ultimo_cierre is not None:
            total_ventas = Decimal(str(ultimo_cierre.efectivo_contado)).quantize(Decimal("0.01"))
        else:
            total_ventas = self.repo.sum_ventas_activas_feria(feria_id)
        total_gastos = self.repo.sum_gastos_feria(feria.id)

        calculo = calcular_liquidacion_feria(
            total_ventas=total_ventas,
            total_gastos=total_gastos,
            bono_comida_solicitado=dto.bono_comida_especial,
        )

        liquidacion = LiquidacionFeria(
            feria_id=feria.id,
            liquidada_por_id=actor.id,
            total_ventas=calculo.total_ventas,
            total_gastos=calculo.total_gastos,
            ganancia_neta=calculo.ganancia_neta,
            porcentaje_margen=calculo.porcentaje_margen,
            recomendada_volver=calculo.recomendada_volver,
            asignacion_por_hermano=calculo.asignacion_por_hermano,
            bono_comida_especial=calculo.bono_comida_especial,
            fondo_comun=calculo.fondo_comun,
        )
        feria.estado = "LIQUIDADA"

        self.repo.add(liquidacion)
        self.repo.commit()
        return serialize_liquidacion(liquidacion, NUMERO_HERMANOS)

    def get_liquidacion(self, feria_id: int) -> dict:
        if not self.repo.get_feria_by_id(feria_id):
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA")

        liq = self.repo.get_liquidacion_by_feria_id(feria_id)
        if not liq:
            raise NotFoundError("La feria todavía no tiene una liquidación registrada.", "LIQUIDACION_NO_ENCONTRADA")
        return serialize_liquidacion(liq, NUMERO_HERMANOS)

    def registrar_cierre_caja(self, feria_id: int, dto: CreateCierreCajaDTO, actor: AuthUser) -> dict:
        feria = self.repo.get_feria_by_id(feria_id)
        if not feria:
            raise NotFoundError("La feria solicitada no existe.", "FERIA_NO_ENCONTRADA")

        if feria.estado not in ("EN_CURSO", "VENTAS_CERRADAS"):
            raise BusinessRuleError(
                mensaje="El cierre de caja solo puede declararse cuando la feria está en curso o con ventas cerradas.",
                codigo="TRANSICION_FERIA_INVALIDA",
                campo="estado",
            )

        ventas_responsable = self.repo.sum_ventas_activas_feria(feria.id, cajero_id=actor.id)
        diferencia = (dto.efectivo_contado - ventas_responsable).quantize(Decimal("0.01"))

        cierre = CierreCaja(
            feria_id=feria.id,
            responsable_id=actor.id,
            efectivo_contado=dto.efectivo_contado,
            ventas_registradas_snapshot=ventas_responsable,
            diferencia=diferencia,
        )
        self.repo.add(cierre)
        self.repo.commit()
        return serialize_cierre_caja(cierre)