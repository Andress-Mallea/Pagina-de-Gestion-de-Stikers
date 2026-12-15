from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from app.common.errors import ValidationError
from app.rules_config import MOTIVOS_ANULACION_VALIDOS

ESTADOS_AUDITORIA_ANULACION = frozenset({"ANULADA", "CAMBIADA"})


def _parse_optional_int(value, campo: str, minimo: int = 1) -> Optional[int]:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError(f"El campo {campo} debe ser un entero.", "CAMPO_INVALIDO", campo)
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"El campo {campo} debe ser un entero.", "CAMPO_INVALIDO", campo) from exc
    if parsed < minimo:
        raise ValidationError(
            f"El campo {campo} debe ser mayor o igual a {minimo}.",
            "CAMPO_INVALIDO",
            campo,
        )
    return parsed


def _parse_optional_bool(value, campo: str) -> Optional[bool]:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("true", "1", "si"):
            return True
        if low in ("false", "0", "no"):
            return False
    raise ValidationError(f"El campo {campo} debe ser booleano.", "CAMPO_INVALIDO", campo)


def _parse_optional_date(value, campo: str) -> Optional[date]:
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValidationError(f"El campo {campo} debe tener formato YYYY-MM-DD.", "FECHA_INVALIDA", campo)
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValidationError(f"El campo {campo} debe tener formato ISO YYYY-MM-DD.", "FECHA_INVALIDA", campo) from exc


@dataclass(frozen=True)
class RentabilidadFilterDTO:
    ciudad: Optional[str] = None
    recomendada_volver: Optional[bool] = None
    desde: Optional[date] = None
    hasta: Optional[date] = None
    q: Optional[str] = None

    @classmethod
    def from_query(cls, params) -> "RentabilidadFilterDTO":
        return cls(
            ciudad=params.get("ciudad", "").strip() or None,
            recomendada_volver=_parse_optional_bool(params.get("recomendada_volver"), "recomendada_volver"),
            desde=_parse_optional_date(params.get("desde"), "desde"),
            hasta=_parse_optional_date(params.get("hasta"), "hasta"),
            q=params.get("q", "").strip() or None,
        )


@dataclass(frozen=True)
class AuditoriaCajaFilterDTO:
    feria_id: Optional[int] = None
    responsable_id: Optional[int] = None
    solo_con_diferencia: Optional[bool] = None

    @classmethod
    def from_query(cls, params) -> "AuditoriaCajaFilterDTO":
        return cls(
            feria_id=_parse_optional_int(params.get("feria_id"), "feria_id", minimo=1),
            responsable_id=_parse_optional_int(params.get("responsable_id"), "responsable_id", minimo=1),
            solo_con_diferencia=_parse_optional_bool(params.get("solo_con_diferencia"), "solo_con_diferencia"),
        )


@dataclass(frozen=True)
class AuditoriaAnulacionFilterDTO:
    feria_id: Optional[int] = None
    estado: Optional[str] = None
    motivo: Optional[str] = None
    anulada_por_id: Optional[int] = None

    @classmethod
    def from_query(cls, params) -> "AuditoriaAnulacionFilterDTO":
        estado = params.get("estado", "").strip().upper() or None
        if estado and estado not in ESTADOS_AUDITORIA_ANULACION:
            raise ValidationError(
                "Filtro estado inválido. Permitidos: ANULADA, CAMBIADA.",
                "ESTADO_INVALIDO",
                "estado",
            )

        motivo = params.get("motivo", "").strip().upper() or None
        if motivo and motivo not in MOTIVOS_ANULACION_VALIDOS:
            raise ValidationError(
                f"Filtro motivo inválido. Permitidos: {', '.join(sorted(MOTIVOS_ANULACION_VALIDOS))}.",
                "MOTIVO_INVALIDO",
                "motivo",
            )

        return cls(
            feria_id=_parse_optional_int(params.get("feria_id"), "feria_id", minimo=1),
            estado=estado,
            motivo=motivo,
            anulada_por_id=_parse_optional_int(params.get("anulada_por_id"), "anulada_por_id", minimo=1),
        )


def serialize_rentabilidad_feria(liq, feria) -> dict:
    return {
        "feria_id": feria.id,
        "nombre": feria.nombre,
        "ciudad": feria.ciudad,
        "fecha_inicio": feria.fecha_inicio.isoformat(),
        "fecha_fin": feria.fecha_fin.isoformat(),
        "total_ventas": str(liq.total_ventas),
        "total_gastos": str(liq.total_gastos),
        "ganancia_neta": str(liq.ganancia_neta),
        "porcentaje_margen": str(liq.porcentaje_margen),
        "recomendada_volver": liq.recomendada_volver,
        "asignacion_por_hermano": str(liq.asignacion_por_hermano),
        "bono_comida_especial": str(liq.bono_comida_especial),
        "fondo_comun": str(liq.fondo_comun),
        "liquidada_en": liq.liquidada_en.isoformat(),
    }


def serialize_auditoria_cierre(cierre, feria, responsable_nombre: str, responsable_email: str) -> dict:
    return {
        "id": cierre.id,
        "feria": {
            "id": feria.id,
            "nombre": feria.nombre,
            "estado": feria.estado,
        },
        "responsable": {
            "id": cierre.responsable_id,
            "nombre": responsable_nombre,
            "email": responsable_email,
        },
        "efectivo_contado": str(cierre.efectivo_contado),
        "ventas_registradas_snapshot": str(cierre.ventas_registradas_snapshot),
        "diferencia": str(cierre.diferencia),
        "cuadra": Decimal(str(cierre.diferencia)) == Decimal("0.00"),
        "declarado_en": cierre.declarado_en.isoformat(),
    }


def serialize_auditoria_anulacion(
    venta,
    feria,
    cajero_nombre: str,
    anulada_por_nombre: Optional[str],
) -> dict:
    return {
        "venta_id": venta.id,
        "codigo_comprobante": venta.codigo_comprobante,
        "feria": {
            "id": feria.id,
            "nombre": feria.nombre,
            "estado": feria.estado,
        },
        "cajero": {
            "id": venta.cajero_id,
            "nombre": cajero_nombre,
        },
        "anulada_por": (
            {"id": venta.anulada_por_id, "nombre": anulada_por_nombre}
            if venta.anulada_por_id is not None
            else None
        ),
        "estado": venta.estado,
        "motivo_anulacion": venta.motivo_anulacion,
        "total": str(venta.total),
        "creado_en": venta.creado_en.isoformat(),
    }