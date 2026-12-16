from dataclasses import dataclass
from typing import Optional, Any
from decimal import Decimal, InvalidOperation
from common.errors import ValidationError
from django.conf import settings
from PIL import Image, UnidentifiedImageError
TIPOS_DEMANDA_VALIDOS = frozenset({"REGULAR", "FAVORITO"})


def _parse_bool_flex(value: Any, campo: str, default: Optional[bool] = None) -> Optional[bool]:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("true", "1", "si", "yes"):
            return True
        if low in ("false", "0", "no"):
            return False
    raise ValidationError(f"El campo {campo} debe ser booleano.", "CAMPO_INVALIDO", campo)


def _parse_int_flex(value: Any, campo: str, minimo: int = 0) -> int:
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
_parse_bool = _parse_bool_flex
_parse_int = _parse_int_flex

def _validate_imagen_file(uploaded_file: Any, *, required: bool) -> Any:
    if uploaded_file is None:
        if required:
            raise ValidationError(
                "La imagen del diseño es obligatoria.",
                "IMAGEN_REQUERIDA",
                "imagen",
            )
        return None

    content_type = (getattr(uploaded_file, "content_type", "") or "").lower()
    if content_type not in settings.DISENO_IMAGEN_ALLOWED_MIMES:
        raise ValidationError(
            "Formato de imagen no permitido. Solo se aceptan JPEG, PNG o WEBP.",
            "IMAGEN_TIPO_INVALIDO",
            "imagen",
        )

    size = getattr(uploaded_file, "size", 0) or 0
    if size <= 0:
        raise ValidationError("El archivo de imagen está vacío.", "IMAGEN_VACIA", "imagen")
    if size > settings.DISENO_IMAGEN_MAX_BYTES:
        max_mb = settings.DISENO_IMAGEN_MAX_BYTES // (1024 * 1024)
        raise ValidationError(
            f"La imagen supera el tamaño máximo permitido de {max_mb} MB.",
            "IMAGEN_DEMASIADO_GRANDE",
            "imagen",
        )

    # Verifica que el binario sea una imagen real y no un archivo renombrado con MIME falso
    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as img:
            fmt = (img.format or "").upper()
            img.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError(
            "El archivo enviado no corresponde a una imagen válida.",
            "IMAGEN_CORRUPTA",
            "imagen",
        ) from exc
    finally:
        uploaded_file.seek(0)

    if fmt not in settings.DISENO_IMAGEN_ALLOWED_FORMATS:
        raise ValidationError(
            "El contenido del archivo no corresponde a JPEG, PNG o WEBP.",
            "IMAGEN_TIPO_INVALIDO",
            "imagen",
        )

    return uploaded_file

def _get_imagen_url(diseno) -> Optional[str]:
    return diseno.imagen.url if getattr(diseno, "imagen", None) else None
@dataclass(frozen=True)
class CreateDisenoDTO:
    titulo: str
    categoria_id: int
    tipo_demanda: str
    stock_actual: int
    stock_minimo: Optional[int]
    es_pieza_clave: bool
    imagen: Any

    @classmethod
    def from_request_data(cls, data: dict, files: dict) -> "CreateDisenoDTO":
        titulo = str(data.get("titulo", "")).strip()
        if len(titulo) < 2 or len(titulo) > 150:
            raise ValidationError("El título debe tener entre 2 y 150 caracteres.", "TITULO_INVALIDO", "titulo")

        categoria_id = _parse_int_flex(data.get("categoria_id"), "categoria_id", minimo=1)
        tipo_demanda = str(data.get("tipo_demanda", "REGULAR")).strip().upper()
        if tipo_demanda not in ("REGULAR", "FAVORITO"):
            raise ValidationError("tipo_demanda debe ser REGULAR o FAVORITO.", "TIPO_DEMANDA_INVALIDO", "tipo_demanda")

        raw_actual = data.get("stock_actual")
        stock_actual = _parse_int_flex(raw_actual, "stock_actual", minimo=0) if raw_actual not in (None, "") else 0

        raw_minimo = data.get("stock_minimo")
        stock_minimo = _parse_int_flex(raw_minimo, "stock_minimo", minimo=0) if raw_minimo not in (None, "") else None

        es_pieza_clave = bool(_parse_bool_flex(data.get("es_pieza_clave"), "es_pieza_clave", default=False))
        imagen = _validate_imagen_file(files.get("imagen"), required=True)

        return cls(
            titulo=titulo,
            categoria_id=categoria_id,
            tipo_demanda=tipo_demanda,
            stock_actual=stock_actual,
            stock_minimo=stock_minimo,
            es_pieza_clave=es_pieza_clave,
            imagen=imagen,
        )


@dataclass(frozen=True)
class UpdateDisenoDTO:
    titulo: Optional[str] = None
    categoria_id: Optional[int] = None
    tipo_demanda: Optional[str] = None
    stock_minimo: Optional[int] = None
    es_pieza_clave: Optional[bool] = None
    activo: Optional[bool] = None
    imagen: Any = None

    @classmethod
    def from_request_data(cls, data: dict, files: dict) -> "UpdateDisenoDTO":
        campos_posibles = {"titulo", "categoria_id", "tipo_demanda", "stock_minimo", "es_pieza_clave", "activo"}
        tiene_imagen = "imagen" in files and files.get("imagen") is not None
        if not tiene_imagen and not any(k in data for k in campos_posibles):
            raise ValidationError("Debes enviar al menos un campo o imagen para actualizar.", "SIN_CAMBIOS")

        titulo = None
        if "titulo" in data:
            titulo = str(data["titulo"]).strip()
            if len(titulo) < 2 or len(titulo) > 150:
                raise ValidationError("El título debe tener entre 2 y 150 caracteres.", "TITULO_INVALIDO", "titulo")

        categoria_id = _parse_int_flex(data["categoria_id"], "categoria_id", minimo=1) if "categoria_id" in data else None

        tipo_demanda = None
        if "tipo_demanda" in data:
            tipo_demanda = str(data["tipo_demanda"]).strip().upper()
            if tipo_demanda not in ("REGULAR", "FAVORITO"):
                raise ValidationError("tipo_demanda debe ser REGULAR o FAVORITO.", "TIPO_DEMANDA_INVALIDO", "tipo_demanda")

        stock_minimo = _parse_int_flex(data["stock_minimo"], "stock_minimo", minimo=0) if "stock_minimo" in data else None
        es_pieza_clave = _parse_bool_flex(data["es_pieza_clave"], "es_pieza_clave") if "es_pieza_clave" in data else None
        activo = _parse_bool_flex(data["activo"], "activo") if "activo" in data else None
        imagen = _validate_imagen_file(files.get("imagen"), required=False)

        return cls(
            titulo=titulo,
            categoria_id=categoria_id,
            tipo_demanda=tipo_demanda,
            stock_minimo=stock_minimo,
            es_pieza_clave=es_pieza_clave,
            activo=activo,
            imagen=imagen,
        )


@dataclass(frozen=True)
class DisenoFilterDTO:
    autor_id: Optional[int] = None
    categoria_id: Optional[int] = None
    tipo_demanda: Optional[str] = None
    bajo_minimo: Optional[bool] = None
    activo: Optional[bool] = True
    q: Optional[str] = None

    @classmethod
    def from_query(cls, params) -> "DisenoFilterDTO":
        autor_id = _parse_int(params["autor_id"], "autor_id", minimo=1) if params.get("autor_id") else None
        categoria_id = _parse_int(params["categoria_id"], "categoria_id", minimo=1) if params.get("categoria_id") else None

        tipo_demanda = params.get("tipo_demanda")
        if tipo_demanda:
            tipo_demanda = tipo_demanda.strip().upper()
            if tipo_demanda not in TIPOS_DEMANDA_VALIDOS:
                raise ValidationError(
                    "tipo_demanda debe ser REGULAR o FAVORITO.",
                    "TIPO_DEMANDA_INVALIDO",
                    "tipo_demanda",
                )

        bajo_minimo = _parse_bool(params["bajo_minimo"], "bajo_minimo") if "bajo_minimo" in params else None
        activo = _parse_bool(params["activo"], "activo") if "activo" in params else True
        q = params.get("q", "").strip() or None

        return cls(
            autor_id=autor_id,
            categoria_id=categoria_id,
            tipo_demanda=tipo_demanda,
            bajo_minimo=bajo_minimo,
            activo=activo,
            q=q,
        )


@dataclass(frozen=True)
class CatalogoPublicoFilterDTO:
    categoria: Optional[str] = None
    q: Optional[str] = None
    solo_disponibles: bool = False

    @classmethod
    def from_query(cls, params) -> "CatalogoPublicoFilterDTO":
        categoria = params.get("categoria", "").strip().upper() or None
        q = params.get("q", "").strip() or None
        solo_disponibles = (
            _parse_bool(params["solo_disponibles"], "solo_disponibles")
            if "solo_disponibles" in params
            else False
        )
        return cls(categoria=categoria, q=q, solo_disponibles=solo_disponibles)


@dataclass(frozen=True)
class GrantConsentDTO:
    beneficiario_id: int

    @classmethod
    def from_dict(cls, data: dict) -> "GrantConsentDTO":
        beneficiario_id = _parse_int(data.get("beneficiario_id"), "beneficiario_id", minimo=1)
        return cls(beneficiario_id=beneficiario_id)


def serialize_diseno_interno(diseno) -> dict:
    """Vista interna para PRODUCTOR, GESTOR_INVENTARIO y ADMIN."""
    return {
        "id": diseno.id,
        "titulo": diseno.titulo,
        "categoria": {
            "id": diseno.categoria.id,
            "codigo": diseno.categoria.codigo,
            "nombre": diseno.categoria.nombre,
            "precio_unitario": str(diseno.categoria.precio_unitario),
        },
        "autor": {
            "id": diseno.autor.id,
            "nombre": diseno.autor.nombre,
            "email": diseno.autor.email,
        },
        "tipo_demanda": diseno.tipo_demanda,
        "stock_actual": diseno.stock_actual,
        "stock_reservado": diseno.stock_reservado,
        "stock_disponible": max(diseno.stock_actual - diseno.stock_reservado, 0),
        "stock_minimo": diseno.stock_minimo,
        "bajo_minimo": diseno.stock_actual < diseno.stock_minimo,
        "es_pieza_clave": diseno.es_pieza_clave,
        "activo": diseno.activo,
        "creado_en": diseno.creado_en.isoformat(),
        "imagen_url": _get_imagen_url(diseno),
    }


def serialize_diseno_publico(diseno) -> dict:
    """Vista pública para CLIENTE (RN-14: oculta stock exacto interno y datos privados)."""
    return {
        "id": diseno.id,
        "titulo": diseno.titulo,
        "categoria": {
            "id": diseno.categoria.id,
            "codigo": diseno.categoria.codigo,
            "nombre": diseno.categoria.nombre,
            "precio_unitario": str(diseno.categoria.precio_unitario),
            "aplica_promo_5x15": diseno.categoria.aplica_promo_5x15,
        },
        "autor_nombre": diseno.autor.nombre,
        "disponible": (diseno.stock_actual - diseno.stock_reservado) > 0,
        "imagen_url": _get_imagen_url(diseno),
    }


def serialize_consentimiento(consentimiento) -> dict:
    return {
        "id": consentimiento.id,
        "diseno_id": consentimiento.diseno_id,
        "otorgado_por_id": consentimiento.otorgado_por_id,
        "beneficiario": {
            "id": consentimiento.beneficiario.id,
            "nombre": consentimiento.beneficiario.nombre,
            "email": consentimiento.beneficiario.email,
        },
        "activo": consentimiento.activo,
        "otorgado_en": consentimiento.otorgado_en.isoformat(),
        "revocado_en": consentimiento.revocado_en.isoformat() if consentimiento.revocado_en else None,
    }
@dataclass(frozen=True)
class UpdateCategoriaPrecioDTO:
    precio_unitario: Decimal

    @classmethod
    def from_dict(cls, data: dict) -> "UpdateCategoriaPrecioDTO":
        raw = data.get("precio_unitario")
        if raw is None or isinstance(raw, bool):
            raise ValidationError(
                "El campo precio_unitario es obligatorio y debe ser numérico.",
                "PRECIO_INVALIDO",
                "precio_unitario",
            )
        try:
            precio = Decimal(str(raw)).quantize(Decimal("0.01"))
        except InvalidOperation as exc:
            raise ValidationError(
                "El campo precio_unitario debe ser un número decimal válido.",
                "PRECIO_INVALIDO",
                "precio_unitario",
            ) from exc

        if precio <= Decimal("0.00"):
            raise ValidationError(
                "El precio_unitario debe ser mayor a 0.",
                "PRECIO_INVALIDO",
                "precio_unitario",
            )
        return cls(precio_unitario=precio)


def serialize_categoria(categoria) -> dict:
    return {
        "id": categoria.id,
        "codigo": categoria.codigo,
        "nombre": categoria.nombre,
        "precio_unitario": str(categoria.precio_unitario),
        "aplica_promo_5x15": categoria.aplica_promo_5x15,
        "plazo_proveedor_dias": categoria.plazo_proveedor_dias,
    }