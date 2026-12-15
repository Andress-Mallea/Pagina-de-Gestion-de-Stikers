from dataclasses import dataclass
from typing import Optional

from common.errors import ValidationError

ETIQUETAS_CONOCIDAS = frozenset({"APTO", "NSFW", "IMPUDICO", "VIOLENTO"})
ESTADOS_ENCARGO_VALIDOS = frozenset({"PENDIENTE", "ACEPTADO", "RECHAZADO", "CANCELADO", "ENTREGADO"})
ESTADOS_RESOLUCION_PRODUCTOR = frozenset({"ACEPTADO", "RECHAZADO", "ENTREGADO"})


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


@dataclass(frozen=True)
class CreateEncargoDTO:
    descripcion: str
    etiqueta_contenido: str
    diseno_reservado_id: Optional[int]

    @classmethod
    def from_dict(cls, data: dict) -> "CreateEncargoDTO":
        descripcion = str(data.get("descripcion", "")).strip()
        if len(descripcion) < 5 or len(descripcion) > 1000:
            raise ValidationError(
                "La descripción del encargo debe tener entre 5 y 1000 caracteres.",
                "DESCRIPCION_INVALIDA",
                "descripcion",
            )

        etiqueta = str(data.get("etiqueta_contenido", "APTO")).strip().upper()
        if etiqueta not in ETIQUETAS_CONOCIDAS:
            raise ValidationError(
                f"etiqueta_contenido inválida. Valores permitidos: {', '.join(sorted(ETIQUETAS_CONOCIDAS))}.",
                "ETIQUETA_INVALIDA",
                "etiqueta_contenido",
            )

        diseno_id = _parse_optional_int(data.get("diseno_reservado_id"), "diseno_reservado_id", minimo=1)
        return cls(
            descripcion=descripcion,
            etiqueta_contenido=etiqueta,
            diseno_reservado_id=diseno_id,
        )


@dataclass(frozen=True)
class ResolverEncargoDTO:
    estado: str

    @classmethod
    def from_dict(cls, data: dict) -> "ResolverEncargoDTO":
        estado = str(data.get("estado", "")).strip().upper()
        if estado not in ESTADOS_RESOLUCION_PRODUCTOR:
            raise ValidationError(
                f"Estado inválido para resolución. Permitidos: {', '.join(sorted(ESTADOS_RESOLUCION_PRODUCTOR))}.",
                "ESTADO_INVALIDO",
                "estado",
            )
        return cls(estado=estado)


@dataclass(frozen=True)
class EncargoFilterDTO:
    estado: Optional[str] = None
    etiqueta_contenido: Optional[str] = None

    @classmethod
    def from_query(cls, params) -> "EncargoFilterDTO":
        estado = params.get("estado", "").strip().upper() or None
        if estado and estado not in ESTADOS_ENCARGO_VALIDOS:
            raise ValidationError("Filtro estado inválido.", "ESTADO_INVALIDO", "estado")

        etiqueta = params.get("etiqueta_contenido", "").strip().upper() or None
        if etiqueta and etiqueta not in ETIQUETAS_CONOCIDAS:
            raise ValidationError("Filtro etiqueta_contenido inválido.", "ETIQUETA_INVALIDA", "etiqueta_contenido")

        return cls(estado=estado, etiqueta_contenido=etiqueta)


def serialize_encargo(encargo, *, include_cliente_email: bool = False) -> dict:
    cliente_data = {
        "id": encargo.cliente.id,
        "nombre": encargo.cliente.nombre,
    }
    if include_cliente_email:
        cliente_data["email"] = encargo.cliente.email

    return {
        "id": encargo.id,
        "cliente": cliente_data,
        "productor": (
            {"id": encargo.productor.id, "nombre": encargo.productor.nombre}
            if encargo.productor_id
            else None
        ),
        "descripcion": encargo.descripcion,
        "etiqueta_contenido": encargo.etiqueta_contenido,
        "estado": encargo.estado,
        "diseno_reservado": (
            {
                "id": encargo.diseno_reservado.id,
                "titulo": encargo.diseno_reservado.titulo,
            }
            if encargo.diseno_reservado_id
            else None
        ),
        "creado_en": encargo.creado_en.isoformat(),
    }