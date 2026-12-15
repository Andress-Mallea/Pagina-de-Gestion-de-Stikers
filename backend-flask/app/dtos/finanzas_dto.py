from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional

from app.common.errors import ValidationError


def _parse_int(value, campo: str, minimo: int = 1) -> int:
    if isinstance(value, bool):
        raise ValidationError(f"El campo {campo} debe ser un entero.", "CAMPO_INVALIDO", campo)
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"El campo {campo} debe ser un entero.", "CAMPO_INVALIDO", campo) from exc
    if parsed < minimo:
        raise ValidationError(f"El campo {campo} debe ser mayor o igual a {minimo}.", "CAMPO_INVALIDO", campo)
    return parsed


def _parse_decimal(value, campo: str, *, allow_zero: bool = False) -> Decimal:
    if value is None or isinstance(value, bool):
        raise ValidationError(f"El campo {campo} es obligatorio y numérico.", "MONTO_INVALIDO", campo)
    try:
        parsed = Decimal(str(value)).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValidationError(f"El campo {campo} debe ser un decimal válido.", "MONTO_INVALIDO", campo) from exc
    if allow_zero:
        if parsed < Decimal("0.00"):
            raise ValidationError(f"El campo {campo} no puede ser negativo.", "MONTO_INVALIDO", campo)
    else:
        if parsed <= Decimal("0.00"):
            raise ValidationError(f"El campo {campo} debe ser mayor a 0.", "MONTO_INVALIDO", campo)
    return parsed


@dataclass(frozen=True)
class CreateGastoDTO:
    tipo_gasto_id: int
    monto: Decimal
    descripcion: str

    @classmethod
    def from_dict(cls, data: dict) -> "CreateGastoDTO":
        tipo_gasto_id = _parse_int(data.get("tipo_gasto_id"), "tipo_gasto_id", minimo=1)
        monto = _parse_decimal(data.get("monto"), "monto", allow_zero=False)
        descripcion = str(data.get("descripcion", "")).strip()
        if len(descripcion) > 255:
            raise ValidationError(
                "La descripción no puede superar 255 caracteres.",
                "DESCRIPCION_INVALIDA",
                "descripcion",
            )
        return cls(tipo_gasto_id=tipo_gasto_id, monto=monto, descripcion=descripcion)


@dataclass(frozen=True)
class GastoFilterDTO:
    tipo_gasto_id: Optional[int] = None

    @classmethod
    def from_query(cls, params) -> "GastoFilterDTO":
        tipo_gasto_id = (
            _parse_int(params["tipo_gasto_id"], "tipo_gasto_id", minimo=1)
            if params.get("tipo_gasto_id")
            else None
        )
        return cls(tipo_gasto_id=tipo_gasto_id)


@dataclass(frozen=True)
class LiquidarFeriaDTO:
    bono_comida_especial: Optional[Decimal] = None

    @classmethod
    def from_dict(cls, data: dict) -> "LiquidarFeriaDTO":
        if not data or data.get("bono_comida_especial") is None:
            return cls(bono_comida_especial=None)
        bono = _parse_decimal(data.get("bono_comida_especial"), "bono_comida_especial", allow_zero=True)
        return cls(bono_comida_especial=bono)


@dataclass(frozen=True)
class CreateCierreCajaDTO:
    efectivo_contado: Decimal

    @classmethod
    def from_dict(cls, data: dict) -> "CreateCierreCajaDTO":
        efectivo = _parse_decimal(data.get("efectivo_contado"), "efectivo_contado", allow_zero=True)
        return cls(efectivo_contado=efectivo)


def serialize_tipo_gasto(tipo) -> dict:
    return {
        "id": tipo.id,
        "codigo": tipo.codigo,
        "nombre": tipo.nombre,
    }


def serialize_gasto(gasto, tipo_gasto=None) -> dict:
    tipo = tipo_gasto or getattr(gasto, "tipo_gasto", None)
    return {
        "id": gasto.id,
        "feria_id": gasto.feria_id,
        "tipo_gasto": serialize_tipo_gasto(tipo) if tipo else {"id": gasto.tipo_gasto_id},
        "registrado_por_id": gasto.registrado_por_id,
        "monto": str(gasto.monto),
        "descripcion": gasto.descripcion,
        "registrado_en": gasto.registrado_en.isoformat(),
    }


def serialize_liquidacion(liq, numero_hermanos: int) -> dict:
    total_por_hermano = (liq.asignacion_por_hermano + liq.bono_comida_especial).quantize(Decimal("0.01"))
    total_reparto = (total_por_hermano * numero_hermanos).quantize(Decimal("0.01"))
    return {
        "id": liq.id,
        "feria_id": liq.feria_id,
        "liquidada_por_id": liq.liquidada_por_id,
        "total_ventas": str(liq.total_ventas),
        "total_gastos": str(liq.total_gastos),
        "ganancia_neta": str(liq.ganancia_neta),
        "porcentaje_margen": str(liq.porcentaje_margen),
        "recomendada_volver": liq.recomendada_volver,
        "numero_hermanos": numero_hermanos,
        "asignacion_por_hermano": str(liq.asignacion_por_hermano),
        "bono_comida_especial": str(liq.bono_comida_especial),
        "total_por_hermano": str(total_por_hermano),
        "total_reparto_personal": str(total_reparto),
        "fondo_comun": str(liq.fondo_comun),
        "liquidada_en": liq.liquidada_en.isoformat(),
    }


def serialize_cierre_caja(cierre) -> dict:
    return {
        "id": cierre.id,
        "feria_id": cierre.feria_id,
        "responsable_id": cierre.responsable_id,
        "efectivo_contado": str(cierre.efectivo_contado),
        "ventas_registradas_snapshot": str(cierre.ventas_registradas_snapshot),
        "diferencia": str(cierre.diferencia),
        "declarado_en": cierre.declarado_en.isoformat(),
    }