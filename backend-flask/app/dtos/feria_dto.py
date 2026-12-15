from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Optional
from decimal import Decimal
from app.common.errors import ValidationError

ESTADOS_FERIA_VALIDOS = frozenset(
    {"POSTULADA", "CONFIRMADA", "EN_CURSO", "VENTAS_CERRADAS", "LIQUIDADA"}
)


def _parse_iso_date(value, campo: str) -> date:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            f"El campo {campo} es obligatorio y debe tener formato YYYY-MM-DD.",
            "FECHA_INVALIDA",
            campo,
        )
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValidationError(
            f"El campo {campo} debe tener formato ISO YYYY-MM-DD.",
            "FECHA_INVALIDA",
            campo,
        ) from exc


def _parse_iso_datetime(value, campo: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(
            f"El campo {campo} es obligatorio y debe tener formato ISO-8601.",
            "FECHA_INVALIDA",
            campo,
        )
    raw = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValidationError(
            f"El campo {campo} debe ser una fecha y hora ISO-8601 válida.",
            "FECHA_INVALIDA",
            campo,
        ) from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@dataclass(frozen=True)
class CreateFeriaDTO:
    nombre: str
    ciudad: str
    fecha_inicio: date
    fecha_fin: date
    cierre_dia_1: datetime

    @classmethod
    def from_dict(cls, data: dict) -> "CreateFeriaDTO":
        nombre = str(data.get("nombre", "")).strip()
        ciudad = str(data.get("ciudad", "")).strip()

        if len(nombre) < 2 or len(nombre) > 150:
            raise ValidationError(
                "El nombre de la feria debe tener entre 2 y 150 caracteres.",
                "NOMBRE_INVALIDO",
                "nombre",
            )
        if len(ciudad) < 2 or len(ciudad) > 100:
            raise ValidationError(
                "La ciudad debe tener entre 2 y 100 caracteres.",
                "CIUDAD_INVALIDA",
                "ciudad",
            )

        fecha_inicio = _parse_iso_date(data.get("fecha_inicio"), "fecha_inicio")
        fecha_fin = _parse_iso_date(data.get("fecha_fin"), "fecha_fin")
        if fecha_fin < fecha_inicio:
            raise ValidationError(
                "La fecha_fin no puede ser anterior a fecha_inicio.",
                "RANGO_FECHAS_INVALIDO",
                "fecha_fin",
            )

        cierre_dia_1 = _parse_iso_datetime(data.get("cierre_dia_1"), "cierre_dia_1")

        return cls(
            nombre=nombre,
            ciudad=ciudad,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            cierre_dia_1=cierre_dia_1,
        )


@dataclass(frozen=True)
class ChangeFeriaEstadoDTO:
    estado: str

    @classmethod
    def from_dict(cls, data: dict) -> "ChangeFeriaEstadoDTO":
        estado = str(data.get("estado", "")).strip().upper()
        if estado not in ESTADOS_FERIA_VALIDOS:
            raise ValidationError(
                f"Estado de feria inválido. Permitidos: {', '.join(sorted(ESTADOS_FERIA_VALIDOS))}.",
                "ESTADO_INVALIDO",
                "estado",
            )
        return cls(estado=estado)


@dataclass(frozen=True)
class FeriaFilterDTO:
    estado: Optional[str] = None
    ciudad: Optional[str] = None
    desde: Optional[date] = None
    hasta: Optional[date] = None
    q: Optional[str] = None

    @classmethod
    def from_query(cls, params) -> "FeriaFilterDTO":
        estado = params.get("estado", "").strip().upper() or None
        if estado and estado not in ESTADOS_FERIA_VALIDOS:
            raise ValidationError("Filtro estado inválido.", "ESTADO_INVALIDO", "estado")

        ciudad = params.get("ciudad", "").strip() or None
        desde = _parse_iso_date(params["desde"], "desde") if params.get("desde") else None
        hasta = _parse_iso_date(params["hasta"], "hasta") if params.get("hasta") else None
        q = params.get("q", "").strip() or None

        return cls(estado=estado, ciudad=ciudad, desde=desde, hasta=hasta, q=q)


def serialize_feria(
    feria,
    *,
    total_ventas_activas: Optional[Decimal] = None,
    ultimo_cierre=None,
    include_resumen_caja: bool = False,
) -> dict:
    payload = {
        "id": feria.id,
        "nombre": feria.nombre,
        "ciudad": feria.ciudad,
        "fecha_inicio": feria.fecha_inicio.isoformat(),
        "fecha_fin": feria.fecha_fin.isoformat(),
        "cierre_dia_1": feria.cierre_dia_1.isoformat(),
        "estado": feria.estado,
        "creado_en": feria.creado_en.isoformat(),
    }
    if include_resumen_caja:
        total_dec = (
            total_ventas_activas if total_ventas_activas is not None else Decimal("0.00")
        ).quantize(Decimal("0.01"))
        payload["total_ventas_activas"] = float(total_dec)
        payload["ultimo_cierre_caja"] = (
            {
                "id": ultimo_cierre.id,
                "efectivo_contado": float(
                    Decimal(str(ultimo_cierre.efectivo_contado)).quantize(Decimal("0.01"))
                ),
                "diferencia": float(
                    Decimal(str(ultimo_cierre.diferencia)).quantize(Decimal("0.01"))
                ),
            }
            if ultimo_cierre is not None
            else None
        )
    return payload
def serialize_feria_disponible(feria) -> dict:
    """Proyección reducida para selección de feria en reservas (sin datos internos, RN-14)."""
    return {
        "id": feria.id,
        "nombre": feria.nombre,
        "ciudad": feria.ciudad,
        "fecha_inicio": feria.fecha_inicio.isoformat(),
        "fecha_fin": feria.fecha_fin.isoformat(),
        "cierre_dia_1": feria.cierre_dia_1.isoformat(),
        "estado": feria.estado,
    }