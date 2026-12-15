from dataclasses import dataclass
from typing import Optional

from app.common.errors import ValidationError

TIPOS_PAGO_VALIDOS = frozenset({"PAGADA", "SIN_PAGAR"})
ESTADOS_RESERVA_VALIDOS = frozenset({"ACTIVA", "ENTREGADA", "EXPIRADA", "CANCELADA"})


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


@dataclass(frozen=True)
class CreateReservaDTO:
    diseno_id: int
    cantidad: int
    tipo_pago: str
    cliente_id: Optional[int] = None
    nombre_cliente: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict) -> "CreateReservaDTO":
        diseno_id = _parse_int(data.get("diseno_id"), "diseno_id", minimo=1)
        cantidad = _parse_int(data.get("cantidad", 1), "cantidad", minimo=1)
        tipo_pago = str(data.get("tipo_pago", "")).strip().upper()
        if tipo_pago not in TIPOS_PAGO_VALIDOS:
            raise ValidationError(
                "tipo_pago debe ser PAGADA o SIN_PAGAR.",
                "TIPO_PAGO_INVALIDO",
                "tipo_pago",
            )

        raw_cliente = data.get("cliente_id")
        cliente_id = (
            _parse_int(raw_cliente, "cliente_id", minimo=1)
            if raw_cliente not in (None, "")
            else None
        )

        raw_nombre = data.get("nombre_cliente")
        nombre_cliente = None
        if raw_nombre is not None:
            if not isinstance(raw_nombre, str):
                raise ValidationError(
                    "El campo nombre_cliente debe ser texto.",
                    "CAMPO_INVALIDO",
                    "nombre_cliente",
                )
            nombre_limpio = raw_nombre.strip()
            if nombre_limpio:
                if len(nombre_limpio) < 2 or len(nombre_limpio) > 120:
                    raise ValidationError(
                        "nombre_cliente debe tener entre 2 y 120 caracteres.",
                        "NOMBRE_CLIENTE_INVALIDO",
                        "nombre_cliente",
                    )
                nombre_cliente = nombre_limpio

        return cls(
            diseno_id=diseno_id,
            cantidad=cantidad,
            tipo_pago=tipo_pago,
            cliente_id=cliente_id,
            nombre_cliente=nombre_cliente,
        )

@dataclass(frozen=True)
class ReservaFilterDTO:
    estado: Optional[str] = None
    tipo_pago: Optional[str] = None

    @classmethod
    def from_query(cls, params) -> "ReservaFilterDTO":
        estado = params.get("estado", "").strip().upper() or None
        if estado and estado not in ESTADOS_RESERVA_VALIDOS:
            raise ValidationError("Filtro estado inválido.", "ESTADO_INVALIDO", "estado")

        tipo_pago = params.get("tipo_pago", "").strip().upper() or None
        if tipo_pago and tipo_pago not in TIPOS_PAGO_VALIDOS:
            raise ValidationError("Filtro tipo_pago inválido.", "TIPO_PAGO_INVALIDO", "tipo_pago")

        return cls(estado=estado, tipo_pago=tipo_pago)

def serialize_reserva(reserva, feria=None, diseno_titulo: Optional[str] = None) -> dict:
    payload = {
        "id": reserva.id,
        "feria_id": reserva.feria_id,
        "cliente_id": reserva.cliente_id,
        "nombre_cliente": reserva.nombre_cliente,
        "diseno": {
            "id": reserva.diseno_id,
            "titulo": diseno_titulo,
        },
        "cantidad": reserva.cantidad,
        "tipo_pago": reserva.tipo_pago,
        "estado": reserva.estado,
        "expira_en": reserva.expira_en.isoformat() if reserva.expira_en else None,
        "creado_en": reserva.creado_en.isoformat(),
    }
    if feria is not None:
        payload["feria"] = {
            "id": feria.id,
            "nombre": feria.nombre,
            "estado": feria.estado,
        }
    return payload