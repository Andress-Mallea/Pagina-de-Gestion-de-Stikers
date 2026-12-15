from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional

from app.common.errors import ValidationError
from app.rules_config import MOTIVOS_ANULACION_VALIDOS

ESTADOS_VENTA_VALIDOS = frozenset({"ACTIVA", "ANULADA", "CAMBIADA"})
TIPOS_OPERACION_ANULACION = frozenset({"ANULACION", "CAMBIO"})


def _parse_int(value, campo: str, minimo: int = 1) -> int:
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


def _parse_decimal(value, campo: str) -> Decimal:
    if value is None or isinstance(value, bool):
        raise ValidationError(f"El campo {campo} es obligatorio y numérico.", "MONTO_INVALIDO", campo)
    try:
        parsed = Decimal(str(value)).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValidationError(f"El campo {campo} debe ser un decimal válido.", "MONTO_INVALIDO", campo) from exc
    if parsed < Decimal("0.00"):
        raise ValidationError(f"El campo {campo} no puede ser negativo.", "MONTO_INVALIDO", campo)
    return parsed


@dataclass(frozen=True)
class CategoriaRefDTO:
    """Proyección de solo lectura de core.categorias_producto."""

    id: int
    codigo: str
    nombre: str
    precio_unitario: Decimal
    aplica_promo_5x15: bool


@dataclass(frozen=True)
class VentaItemInputDTO:
    categoria_id: int
    cantidad: int
    sticker_regalo_diseno_id: Optional[int] = None

    @classmethod
    def from_dict(cls, data: dict) -> "VentaItemInputDTO":
        if not isinstance(data, dict):
            raise ValidationError("Cada elemento de items debe ser un objeto JSON.", "ITEM_INVALIDO", "items")
        categoria_id = _parse_int(data.get("categoria_id"), "categoria_id", minimo=1)
        cantidad = _parse_int(data.get("cantidad"), "cantidad", minimo=1)
        raw_regalo = data.get("sticker_regalo_diseno_id")
        regalo_id = (
            _parse_int(raw_regalo, "sticker_regalo_diseno_id", minimo=1)
            if raw_regalo is not None
            else None
        )
        return cls(
            categoria_id=categoria_id,
            cantidad=cantidad,
            sticker_regalo_diseno_id=regalo_id,
        )


@dataclass(frozen=True)
class CreateVentaDTO:
    items: tuple[VentaItemInputDTO, ...]
    modo_promo_optimizado: bool
    monto_recibido: Decimal
    cliente_id: Optional[int] = None

    @classmethod
    def from_dict(cls, data: dict) -> "CreateVentaDTO":
        raw_items = data.get("items")
        if not isinstance(raw_items, list) or len(raw_items) == 0:
            raise ValidationError(
                "Debes incluir al menos un producto en items.",
                "ITEMS_REQUERIDOS",
                "items",
            )
        items = tuple(VentaItemInputDTO.from_dict(item) for item in raw_items)
        modo_optimizado = _parse_bool(data.get("modo_promo_optimizado", False), "modo_promo_optimizado")
        monto_recibido = _parse_decimal(data.get("monto_recibido"), "monto_recibido")
        raw_cliente = data.get("cliente_id")
        cliente_id = _parse_int(raw_cliente, "cliente_id", minimo=1) if raw_cliente is not None else None
        return cls(
            items=items,
            modo_promo_optimizado=modo_optimizado,
            monto_recibido=monto_recibido,
            cliente_id=cliente_id,
        )


@dataclass(frozen=True)
class AnularVentaDTO:
    tipo: str
    motivo: str

    @classmethod
    def from_dict(cls, data: dict) -> "AnularVentaDTO":
        tipo = str(data.get("tipo", "ANULACION")).strip().upper()
        if tipo not in TIPOS_OPERACION_ANULACION:
            raise ValidationError(
                "El campo tipo debe ser ANULACION o CAMBIO.",
                "TIPO_ANULACION_INVALIDO",
                "tipo",
            )
        motivo = str(data.get("motivo", "")).strip().upper()
        if motivo not in MOTIVOS_ANULACION_VALIDOS:
            raise ValidationError(
                f"Motivo inválido. Permitidos: {', '.join(sorted(MOTIVOS_ANULACION_VALIDOS))}.",
                "MOTIVO_INVALIDO",
                "motivo",
            )
        return cls(tipo=tipo, motivo=motivo)


@dataclass(frozen=True)
class VentaFilterDTO:
    estado: Optional[str] = None
    cajero_id: Optional[int] = None

    @classmethod
    def from_query(cls, params) -> "VentaFilterDTO":
        estado = params.get("estado", "").strip().upper() or None
        if estado and estado not in ESTADOS_VENTA_VALIDOS:
            raise ValidationError("Filtro estado inválido.", "ESTADO_INVALIDO", "estado")
        cajero_id = _parse_int(params["cajero_id"], "cajero_id", minimo=1) if params.get("cajero_id") else None
        return cls(estado=estado, cajero_id=cajero_id)


def serialize_venta(venta, categorias_map: Optional[dict[int, CategoriaRefDTO]] = None) -> dict:
    serialized_items = []
    for item in venta.items:
        cat = categorias_map.get(item.categoria_id) if categorias_map else None
        serialized_items.append(
            {
                "id": item.id,
                "categoria_id": item.categoria_id,
                "categoria_codigo": cat.codigo if cat else None,
                "categoria_nombre": cat.nombre if cat else None,
                "cantidad": item.cantidad,
                "precio_unitario": str(item.precio_unitario),
                "subtotal_linea": str(item.subtotal_linea),
                "diseno_regalo_id": item.diseno_regalo_id,
            }
        )

    return {
        "id": venta.id,
        "codigo_comprobante": venta.codigo_comprobante,
        "feria_id": venta.feria_id,
        "cajero_id": venta.cajero_id,
        "cliente_id": venta.cliente_id,
        "subtotal": str(venta.subtotal),
        "descuento_promo": str(venta.descuento_promo),
        "total": str(venta.total),
        "monto_recibido": str(venta.monto_recibido),
        "vuelto": str(venta.vuelto),
        "estado": venta.estado,
        "motivo_anulacion": venta.motivo_anulacion,
        "anulada_por_id": venta.anulada_por_id,
        "items": serialized_items,
        "creado_en": venta.creado_en.isoformat(),
    }
def serialize_comprobante_cliente(
    venta,
    feria,
    categorias_map: Optional[dict[int, CategoriaRefDTO]],
    puede_devolver: bool,
) -> dict:
    """Vista de comprobante para CLIENTE (HU-09 / RN-14): sin datos internos ni de terceros."""
    serialized_items = []
    for item in venta.items:
        cat = categorias_map.get(item.categoria_id) if categorias_map else None
        serialized_items.append(
            {
                "categoria_codigo": cat.codigo if cat else None,
                "categoria_nombre": cat.nombre if cat else None,
                "cantidad": item.cantidad,
                "precio_unitario": str(item.precio_unitario),
                "subtotal_linea": str(item.subtotal_linea),
            }
        )

    return {
        "id": venta.id,
        "codigo_comprobante": venta.codigo_comprobante,
        "feria": {
            "id": feria.id,
            "nombre": feria.nombre,
            "ciudad": feria.ciudad,
            "estado": feria.estado,
        },
        "puede_devolver": puede_devolver,
        "subtotal": str(venta.subtotal),
        "descuento_promo": str(venta.descuento_promo),
        "total": str(venta.total),
        "estado": venta.estado,
        "items": serialized_items,
        "creado_en": venta.creado_en.isoformat(),
    }