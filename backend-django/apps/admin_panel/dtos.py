from dataclasses import dataclass
from typing import Optional

from apps.identidad.dtos import PERMISOS_POR_ROL
from common.errors import ValidationError

ROLES_VALIDOS = frozenset({"PRODUCTOR", "CAJERA", "GESTOR_INVENTARIO", "CLIENTE", "ADMIN"})
TIPOS_DEMANDA_VALIDOS = frozenset({"REGULAR", "FAVORITO"})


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


@dataclass(frozen=True)
class AdminInventarioFilterDTO:
    categoria_id: Optional[int] = None
    autor_id: Optional[int] = None
    tipo_demanda: Optional[str] = None
    bajo_minimo: Optional[bool] = None
    activo: Optional[bool] = True
    q: Optional[str] = None

    @classmethod
    def from_query(cls, params) -> "AdminInventarioFilterDTO":
        categoria_id = _parse_optional_int(params.get("categoria_id"), "categoria_id", minimo=1)
        autor_id = _parse_optional_int(params.get("autor_id"), "autor_id", minimo=1)

        tipo_demanda = params.get("tipo_demanda", "").strip().upper() or None
        if tipo_demanda and tipo_demanda not in TIPOS_DEMANDA_VALIDOS:
            raise ValidationError(
                "tipo_demanda debe ser REGULAR o FAVORITO.",
                "TIPO_DEMANDA_INVALIDO",
                "tipo_demanda",
            )

        bajo_minimo = _parse_bool(params["bajo_minimo"], "bajo_minimo") if "bajo_minimo" in params else None
        activo = _parse_bool(params["activo"], "activo") if "activo" in params else True
        q = params.get("q", "").strip() or None

        return cls(
            categoria_id=categoria_id,
            autor_id=autor_id,
            tipo_demanda=tipo_demanda,
            bajo_minimo=bajo_minimo,
            activo=activo,
            q=q,
        )


@dataclass(frozen=True)
class AdminUsuarioFilterDTO:
    rol: Optional[str] = None
    activo: Optional[bool] = None
    q: Optional[str] = None

    @classmethod
    def from_query(cls, params) -> "AdminUsuarioFilterDTO":
        rol = params.get("rol", "").strip().upper() or None
        if rol and rol not in ROLES_VALIDOS:
            raise ValidationError("Filtro rol inválido.", "ROL_INVALIDO", "rol")

        activo = _parse_bool(params["activo"], "activo") if "activo" in params else None
        q = params.get("q", "").strip() or None
        return cls(rol=rol, activo=activo, q=q)


@dataclass(frozen=True)
class UpdateUsuarioAdminDTO:
    rol: Optional[str] = None
    activo: Optional[bool] = None

    @classmethod
    def from_dict(cls, data: dict) -> "UpdateUsuarioAdminDTO":
        if not data or ("rol" not in data and "activo" not in data):
            raise ValidationError(
                "Debes enviar al menos rol o activo para actualizar el usuario.",
                "SIN_CAMBIOS",
            )

        rol = None
        if "rol" in data:
            rol = str(data["rol"]).strip().upper()
            if rol not in ROLES_VALIDOS:
                raise ValidationError(
                    f"Rol inválido. Permitidos: {', '.join(sorted(ROLES_VALIDOS))}.",
                    "ROL_INVALIDO",
                    "rol",
                )

        activo = _parse_bool(data["activo"], "activo") if "activo" in data else None
        return cls(rol=rol, activo=activo)


def serialize_ranking_diseno(diseno) -> dict:
    stock_disponible = max(diseno.stock_actual - diseno.stock_reservado, 0)
    return {
        "diseno_id": diseno.id,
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
        },
        "tipo_demanda": diseno.tipo_demanda,
        "es_pieza_clave": diseno.es_pieza_clave,
        "stock_actual": diseno.stock_actual,
        "stock_reservado": diseno.stock_reservado,
        "stock_disponible": stock_disponible,
        "stock_minimo": diseno.stock_minimo,
        "bajo_minimo": diseno.stock_actual < diseno.stock_minimo,
        "deficit": int(getattr(diseno, "deficit", max(diseno.stock_minimo - diseno.stock_actual, 0))),
        "unidades_vendidas": int(getattr(diseno, "unidades_vendidas", 0)),
        "unidades_merma": int(getattr(diseno, "unidades_merma", 0)),
        "activo": diseno.activo,
    }


def serialize_usuario_admin(usuario, proveedores_oauth: list[str]) -> dict:
    rol_codigo = usuario.rol.codigo
    return {
        "id": usuario.id,
        "email": usuario.email,
        "nombre": usuario.nombre,
        "rol": rol_codigo,
        "rol_nombre": usuario.rol.nombre,
        "permisos": PERMISOS_POR_ROL.get(rol_codigo, []),
        "activo": usuario.activo,
        "tiene_password": bool(usuario.password_hash),
        "proveedores_oauth": sorted(proveedores_oauth),
        "token_version": usuario.token_version,
    }


def serialize_rol(rol) -> dict:
    return {
        "id": rol.id,
        "codigo": rol.codigo,
        "nombre": rol.nombre,
        "permisos": PERMISOS_POR_ROL.get(rol.codigo, []),
    }