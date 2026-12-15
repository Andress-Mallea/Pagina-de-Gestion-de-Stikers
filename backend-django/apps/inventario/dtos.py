from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional

from common.errors import ValidationError

TIPOS_RESOLUCION_VALIDOS = frozenset({"PRECIO_BS1", "DESCUENTO", "PERDIDA", "BAJA_VENDIDO"})
OPERACIONES_STOCK_INTERNO = frozenset(
    {"DESCONTAR_REGALO", "BLOQUEAR_RESERVA", "LIBERAR_RESERVA", "ENTREGAR_RESERVA", "REINGRESAR"}
)


def _parse_int(value, campo: str, minimo: int = 0) -> int:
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


def _parse_bool(value, campo: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("true", "1", "si"):
            return True
        if low in ("false", "0", "no"):
            return False
    raise ValidationError(f"El campo {campo} debe ser booleano.", "CAMPO_INVALIDO", campo)


def _parse_optional_decimal(value, campo: str) -> Optional[Decimal]:
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValidationError(f"El campo {campo} debe ser numérico.", "CAMPO_INVALIDO", campo)
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValidationError(f"El campo {campo} debe ser un decimal válido.", "CAMPO_INVALIDO", campo) from exc


@dataclass(frozen=True)
class CreateConteoFeriaDTO:
    diseno_id: int
    cantidad_inicial: int
    reimpresiones_intermedias: int
    cantidad_final: Optional[int]

    @classmethod
    def from_dict(cls, data: dict) -> "CreateConteoFeriaDTO":
        diseno_id = _parse_int(data.get("diseno_id"), "diseno_id", minimo=1)
        cantidad_inicial = _parse_int(data.get("cantidad_inicial"), "cantidad_inicial", minimo=0)
        reimpresiones = _parse_int(data.get("reimpresiones_intermedias", 0), "reimpresiones_intermedias", minimo=0)
        raw_final = data.get("cantidad_final")
        cantidad_final = _parse_int(raw_final, "cantidad_final", minimo=0) if raw_final is not None else None
        return cls(
            diseno_id=diseno_id,
            cantidad_inicial=cantidad_inicial,
            reimpresiones_intermedias=reimpresiones,
            cantidad_final=cantidad_final,
        )


@dataclass(frozen=True)
class UpdateConteoFeriaDTO:
    reimpresiones_intermedias: Optional[int] = None
    cantidad_final: Optional[int] = None

    @classmethod
    def from_dict(cls, data: dict) -> "UpdateConteoFeriaDTO":
        if not data or ("reimpresiones_intermedias" not in data and "cantidad_final" not in data):
            raise ValidationError(
                "Debes enviar reimpresiones_intermedias y/o cantidad_final.",
                "SIN_CAMBIOS",
            )
        reimp = (
            _parse_int(data["reimpresiones_intermedias"], "reimpresiones_intermedias", minimo=0)
            if "reimpresiones_intermedias" in data
            else None
        )
        final = (
            _parse_int(data["cantidad_final"], "cantidad_final", minimo=0)
            if "cantidad_final" in data and data["cantidad_final"] is not None
            else None
        )
        return cls(reimpresiones_intermedias=reimp, cantidad_final=final)


@dataclass(frozen=True)
class ConteoFilterDTO:
    diseno_id: Optional[int] = None
    solo_pendientes: Optional[bool] = None

    @classmethod
    def from_query(cls, params) -> "ConteoFilterDTO":
        diseno_id = _parse_int(params["diseno_id"], "diseno_id", minimo=1) if params.get("diseno_id") else None
        solo_pendientes = (
            _parse_bool(params["solo_pendientes"], "solo_pendientes")
            if "solo_pendientes" in params
            else None
        )
        return cls(diseno_id=diseno_id, solo_pendientes=solo_pendientes)


@dataclass(frozen=True)
class CreateMermaDTO:
    diseno_id: int
    cantidad: int
    tipo_resolucion: str
    descuento_porcentaje: Optional[Decimal]

    @classmethod
    def from_dict(cls, data: dict) -> "CreateMermaDTO":
        diseno_id = _parse_int(data.get("diseno_id"), "diseno_id", minimo=1)
        cantidad = _parse_int(data.get("cantidad"), "cantidad", minimo=1)
        tipo_resolucion = str(data.get("tipo_resolucion", "")).strip().upper()
        if tipo_resolucion not in TIPOS_RESOLUCION_VALIDOS:
            raise ValidationError(
                f"tipo_resolucion inválido. Permitidos: {', '.join(sorted(TIPOS_RESOLUCION_VALIDOS))}.",
                "RESOLUCION_INVALIDA",
                "tipo_resolucion",
            )
        descuento = _parse_optional_decimal(data.get("descuento_porcentaje"), "descuento_porcentaje")
        return cls(
            diseno_id=diseno_id,
            cantidad=cantidad,
            tipo_resolucion=tipo_resolucion,
            descuento_porcentaje=descuento,
        )


@dataclass(frozen=True)
class MermaFilterDTO:
    categoria_id: Optional[int] = None
    tipo_resolucion: Optional[str] = None

    @classmethod
    def from_query(cls, params) -> "MermaFilterDTO":
        categoria_id = (
            _parse_int(params["categoria_id"], "categoria_id", minimo=1) if params.get("categoria_id") else None
        )
        tipo_resolucion = params.get("tipo_resolucion", "").strip().upper() or None
        if tipo_resolucion and tipo_resolucion not in TIPOS_RESOLUCION_VALIDOS:
            raise ValidationError("Filtro tipo_resolucion inválido.", "RESOLUCION_INVALIDA", "tipo_resolucion")
        return cls(categoria_id=categoria_id, tipo_resolucion=tipo_resolucion)


@dataclass(frozen=True)
class InternalStockMovementDTO:
    operacion: str
    diseno_id: int
    cantidad: int

    @classmethod
    def from_dict(cls, data: dict) -> "InternalStockMovementDTO":
        operacion = str(data.get("operacion", "")).strip().upper()
        if operacion not in OPERACIONES_STOCK_INTERNO:
            raise ValidationError(
                f"Operación de stock inválida. Permitidas: {', '.join(sorted(OPERACIONES_STOCK_INTERNO))}.",
                "OPERACION_INVALIDA",
                "operacion",
            )
        diseno_id = _parse_int(data.get("diseno_id"), "diseno_id", minimo=1)
        cantidad = _parse_int(data.get("cantidad"), "cantidad", minimo=1)
        return cls(operacion=operacion, diseno_id=diseno_id, cantidad=cantidad)


def serialize_conteo(conteo) -> dict:
    disponible_total = conteo.cantidad_inicial + conteo.reimpresiones_intermedias
    vendidas = (disponible_total - conteo.cantidad_final) if conteo.cantidad_final is not None else None
    return {
        "id": conteo.id,
        "feria_id": conteo.feria_id,
        "diseno": {
            "id": conteo.diseno.id,
            "titulo": conteo.diseno.titulo,
            "categoria_codigo": conteo.diseno.categoria.codigo,
        },
        "gestor": {
            "id": conteo.gestor.id,
            "nombre": conteo.gestor.nombre,
        },
        "cantidad_inicial": conteo.cantidad_inicial,
        "reimpresiones_intermedias": conteo.reimpresiones_intermedias,
        "cantidad_final": conteo.cantidad_final,
        "unidades_vendidas_calculadas": vendidas,
        "registrado_en": conteo.registrado_en.isoformat(),
    }


def serialize_merma(merma) -> dict:
    return {
        "id": merma.id,
        "diseno": {
            "id": merma.diseno.id,
            "titulo": merma.diseno.titulo,
            "categoria_codigo": merma.diseno.categoria.codigo,
            "stock_actual": merma.diseno.stock_actual,
        },
        "gestor": {
            "id": merma.gestor.id,
            "nombre": merma.gestor.nombre,
        },
        "cantidad": merma.cantidad,
        "tipo_resolucion": merma.tipo_resolucion,
        "descuento_porcentaje": str(merma.descuento_porcentaje) if merma.descuento_porcentaje is not None else None,
        "precio_liquidacion": str(merma.precio_liquidacion) if merma.precio_liquidacion is not None else None,
        "registrado_en": merma.registrado_en.isoformat(),
    }