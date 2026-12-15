from dataclasses import dataclass
from datetime import date
from typing import Optional

from django.utils import timezone

from common.errors import ValidationError

ESTADOS_PEDIDO_VALIDOS = frozenset({"SOLICITADO", "RECIBIDO", "CANCELADO"})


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


def _parse_iso_date(value, campo: str, *, default_today: bool = False) -> date:
    if value is None or (isinstance(value, str) and not value.strip()):
        if default_today:
            return timezone.localdate()
        raise ValidationError(
            f"El campo {campo} es obligatorio y debe tener formato YYYY-MM-DD.",
            "FECHA_INVALIDA",
            campo,
        )
    if not isinstance(value, str):
        raise ValidationError(
            f"El campo {campo} debe tener formato YYYY-MM-DD.",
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


@dataclass(frozen=True)
class FeriaRefDTO:
    """Proyección de solo lectura de ops.ferias (esquema propiedad de Flask)."""

    id: int
    nombre: str
    fecha_inicio: date
    fecha_fin: date
    estado: str


@dataclass(frozen=True)
class CreatePedidoProveedorDTO:
    feria_id: int
    categoria_id: int
    cantidad: int
    fecha_pedido: date

    @classmethod
    def from_dict(cls, data: dict) -> "CreatePedidoProveedorDTO":
        feria_id = _parse_int(data.get("feria_id"), "feria_id", minimo=1)
        categoria_id = _parse_int(data.get("categoria_id"), "categoria_id", minimo=1)
        cantidad = _parse_int(data.get("cantidad"), "cantidad", minimo=1)
        fecha_pedido = _parse_iso_date(data.get("fecha_pedido"), "fecha_pedido", default_today=True)
        return cls(
            feria_id=feria_id,
            categoria_id=categoria_id,
            cantidad=cantidad,
            fecha_pedido=fecha_pedido,
        )


@dataclass(frozen=True)
class PedidoProveedorFilterDTO:
    feria_id: Optional[int] = None
    categoria_id: Optional[int] = None
    estado: Optional[str] = None

    @classmethod
    def from_query(cls, params) -> "PedidoProveedorFilterDTO":
        feria_id = _parse_int(params["feria_id"], "feria_id", minimo=1) if params.get("feria_id") else None
        categoria_id = (
            _parse_int(params["categoria_id"], "categoria_id", minimo=1) if params.get("categoria_id") else None
        )
        estado = params.get("estado", "").strip().upper() or None
        if estado and estado not in ESTADOS_PEDIDO_VALIDOS:
            raise ValidationError("Filtro estado inválido.", "ESTADO_INVALIDO", "estado")
        return cls(feria_id=feria_id, categoria_id=categoria_id, estado=estado)


@dataclass(frozen=True)
class CreateLoteImpresionDTO:
    diseno_id: int
    cantidad: int
    fecha_lote: date

    @classmethod
    def from_dict(cls, data: dict) -> "CreateLoteImpresionDTO":
        diseno_id = _parse_int(data.get("diseno_id"), "diseno_id", minimo=1)
        cantidad = _parse_int(data.get("cantidad"), "cantidad", minimo=1)
        fecha_lote = _parse_iso_date(data.get("fecha_lote"), "fecha_lote", default_today=True)
        return cls(diseno_id=diseno_id, cantidad=cantidad, fecha_lote=fecha_lote)


@dataclass(frozen=True)
class LoteImpresionFilterDTO:
    diseno_id: Optional[int] = None
    desde: Optional[date] = None
    hasta: Optional[date] = None

    @classmethod
    def from_query(cls, params) -> "LoteImpresionFilterDTO":
        diseno_id = _parse_int(params["diseno_id"], "diseno_id", minimo=1) if params.get("diseno_id") else None
        desde = _parse_iso_date(params["desde"], "desde") if params.get("desde") else None
        hasta = _parse_iso_date(params["hasta"], "hasta") if params.get("hasta") else None
        return cls(diseno_id=diseno_id, desde=desde, hasta=hasta)


def serialize_pedido_proveedor(pedido, feria_ref: Optional[FeriaRefDTO] = None) -> dict:
    payload = {
        "id": pedido.id,
        "feria_id": pedido.feria_id,
        "categoria": {
            "id": pedido.categoria.id,
            "codigo": pedido.categoria.codigo,
            "nombre": pedido.categoria.nombre,
        },
        "productor": {
            "id": pedido.productor.id,
            "nombre": pedido.productor.nombre,
        },
        "cantidad": pedido.cantidad,
        "fecha_pedido": pedido.fecha_pedido.isoformat(),
        "estado": pedido.estado,
        "creado_en": pedido.creado_en.isoformat(),
    }
    if feria_ref is not None:
        payload["dias_anticipacion"] = (feria_ref.fecha_inicio - pedido.fecha_pedido).days
    return payload


def serialize_lote_impresion(lote) -> dict:
    diseno = lote.diseno
    return {
        "id": lote.id,
        "diseno": {
            "id": diseno.id,
            "titulo": diseno.titulo,
            "tipo_demanda": diseno.tipo_demanda,
            "stock_actual": diseno.stock_actual,
            "stock_minimo": diseno.stock_minimo,
            "bajo_minimo": diseno.stock_actual < diseno.stock_minimo,
        },
        "productor": {
            "id": lote.productor.id,
            "nombre": lote.productor.nombre,
        },
        "cantidad": lote.cantidad,
        "fecha_lote": lote.fecha_lote.isoformat(),
        "creado_en": lote.creado_en.isoformat(),
    }


def serialize_alerta_stock(diseno) -> dict:
    deficit = max(diseno.stock_minimo - diseno.stock_actual, 0)
    return {
        "diseno_id": diseno.id,
        "titulo": diseno.titulo,
        "categoria": {
            "id": diseno.categoria.id,
            "codigo": diseno.categoria.codigo,
            "nombre": diseno.categoria.nombre,
        },
        "tipo_demanda": diseno.tipo_demanda,
        "es_pieza_clave": diseno.es_pieza_clave,
        "stock_actual": diseno.stock_actual,
        "stock_minimo": diseno.stock_minimo,
        "deficit": deficit,
    }