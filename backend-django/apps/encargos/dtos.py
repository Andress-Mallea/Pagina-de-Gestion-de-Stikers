from dataclasses import dataclass
from typing import Optional

from common.errors import ValidationError

TIPOS_ENCARGO_VALIDOS = frozenset({"NUEVO", "EXISTENTE"})
ETIQUETAS_CONTENIDO_VALIDAS = frozenset({"APTO", "NSFW", "IMPUDICO", "VIOLENTO"})
ESTADOS_ENCARGO_VALIDOS = frozenset({"PENDIENTE", "ACEPTADO", "RECHAZADO", "CANCELADO", "ENTREGADO"})
ESTADOS_RESOLUCION_PRODUCTOR = frozenset({"ACEPTADO", "RECHAZADO", "ENTREGADO"})


def _parse_int_encargo(value, campo: str, minimo: int = 1) -> int:
    if value is None or value == "" or isinstance(value, bool):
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
    tipo_encargo: str
    descripcion: str
    etiqueta_contenido: str
    cantidad: int
    diseno_id: Optional[int] = None
    titulo: Optional[str] = None
    notas: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict) -> "CreateEncargoDTO":
        tipo_encargo = str(data.get("tipo_encargo", "NUEVO")).strip().upper()
        if tipo_encargo not in TIPOS_ENCARGO_VALIDOS:
            raise ValidationError(
                "tipo_encargo debe ser NUEVO o EXISTENTE.",
                "TIPO_ENCARGO_INVALIDO",
                "tipo_encargo",
            )

        cantidad = _parse_int_encargo(data.get("cantidad", 1), "cantidad", minimo=1)

        # Acepta diseno_id (nuevo contrato) y diseno_reservado_id (retrocompatibilidad)
        raw_diseno = data.get("diseno_id")
        if raw_diseno in (None, ""):
            raw_diseno = data.get("diseno_reservado_id")
        diseno_id = (
            _parse_int_encargo(raw_diseno, "diseno_id", minimo=1)
            if raw_diseno not in (None, "")
            else None
        )

        titulo = str(data.get("titulo") or "").strip() or None
        notas = str(data.get("notas") or "").strip() or None
        descripcion = str(data.get("descripcion") or "").strip()

        raw_etiqueta = data.get("etiqueta_contenido")
        if raw_etiqueta in (None, "") and tipo_encargo == "EXISTENTE":
            etiqueta = "APTO"
        else:
            etiqueta = str(raw_etiqueta or "").strip().upper()
            if etiqueta not in ETIQUETAS_CONTENIDO_VALIDAS:
                raise ValidationError(
                    "etiqueta_contenido inválida. Permitidas: APTO, NSFW, IMPUDICO, VIOLENTO.",
                    "ETIQUETA_CONTENIDO_INVALIDA",
                    "etiqueta_contenido",
                )

        if tipo_encargo == "EXISTENTE":
            if diseno_id is None:
                raise ValidationError(
                    "Debes seleccionar un diseño existente (diseno_id).",
                    "DISENO_REQUERIDO",
                    "diseno_id",
                )
        else:
            if len(descripcion) < 5:
                raise ValidationError(
                    "La descripción del encargo nuevo es obligatoria (mínimo 5 caracteres).",
                    "DESCRIPCION_INVALIDA",
                    "descripcion",
                )

        return cls(
            tipo_encargo=tipo_encargo,
            descripcion=descripcion,
            etiqueta_contenido=etiqueta,
            cantidad=cantidad,
            diseno_id=diseno_id,
            titulo=titulo,
            notas=notas,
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
        if etiqueta and etiqueta not in ETIQUETAS_CONTENIDO_VALIDAS:
            raise ValidationError("Filtro etiqueta_contenido inválido.", "ETIQUETA_INVALIDA", "etiqueta_contenido")

        return cls(estado=estado, etiqueta_contenido=etiqueta)


def serialize_encargo(encargo, *, include_cliente_email: bool = False) -> dict:
    diseno = encargo.diseno_reservado
    imagen_url = diseno.imagen.url if (diseno and getattr(diseno, "imagen", None)) else None
    payload = {
        "id": encargo.id,
        "tipo_encargo": encargo.tipo_encargo,
        "cantidad": encargo.cantidad,
        "descripcion": encargo.descripcion,
        "etiqueta_contenido": encargo.etiqueta_contenido,
        "estado": encargo.estado,
        "cliente_id": encargo.cliente_id,
        "cliente_nombre": encargo.cliente.nombre if encargo.cliente_id else None,
        "productor_id": encargo.productor_id,
        "productor_nombre": encargo.productor.nombre if encargo.productor_id else None,
        "diseno_id": encargo.diseno_reservado_id,
        "diseno_reservado_id": encargo.diseno_reservado_id,
        "diseno_titulo": diseno.titulo if diseno else None,
        "diseno_imagen_url": imagen_url,
        "creado_en": encargo.creado_en.isoformat(),
    }
    if include_cliente_email and encargo.cliente_id:
        payload["cliente_email"] = encargo.cliente.email
    return payload