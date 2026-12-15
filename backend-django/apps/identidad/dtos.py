from dataclasses import dataclass

from common.errors import ValidationError

# Trazabilidad directa con el mapa de roles de README.md
PERMISOS_POR_ROL: dict[str, list[str]] = {
    "PRODUCTOR": [
        "disenos:propios",
        "consentimientos:propios",
        "lotes:crear",
        "pedidos_proveedor:crear",
        "encargos:resolver",
    ],
    "CAJERA": [
        "pos:operar",
        "ferias:estado",
        "ventas:anular_en_curso",
        "gastos:registrar",
        "ferias:liquidar",
    ],
    "GESTOR_INVENTARIO": [
        "disenos:propios",
        "conteos:registrar",
        "mermas:registrar",
        "reservas:gestionar",
    ],
    "CLIENTE": [
        "catalogo:ver",
        "reservas:propias",
        "encargos:propios",
        "comprobantes:propios",
    ],
    "ADMIN": [
        "admin:inventario_ranking",
        "admin:rentabilidad_ferias",
        "admin:auditoria_caja",
        "admin:usuarios_roles",
    ],
}


@dataclass(frozen=True)
class RegisterDTO:
    email: str
    nombre: str
    password: str

    @classmethod
    def from_dict(cls, data: dict) -> "RegisterDTO":
        email = str(data.get("email", "")).strip().lower()
        nombre = str(data.get("nombre", "")).strip()
        password = str(data.get("password", ""))

        if not email or "@" not in email:
            raise ValidationError("Ingresa un correo electrónico válido.", "EMAIL_INVALIDO", "email")
        if len(nombre) < 2:
            raise ValidationError("El nombre debe tener al menos 2 caracteres.", "NOMBRE_INVALIDO", "nombre")
        if len(password) < 8:
            raise ValidationError("La contraseña debe tener al menos 8 caracteres.", "PASSWORD_DEBIL", "password")
        return cls(email=email, nombre=nombre, password=password)


@dataclass(frozen=True)
class LoginDTO:
    email: str
    password: str

    @classmethod
    def from_dict(cls, data: dict) -> "LoginDTO":
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        if not email or not password:
            raise ValidationError("Debes enviar email y contraseña.", "CREDENCIALES_INCOMPLETAS", "email")
        return cls(email=email, password=password)


@dataclass(frozen=True)
class ExchangeCodeDTO:
    code: str

    @classmethod
    def from_dict(cls, data: dict) -> "ExchangeCodeDTO":
        code = str(data.get("code", "")).strip()
        if not code:
            raise ValidationError("El código de intercambio OAuth es obligatorio.", "CODIGO_REQUERIDO", "code")
        return cls(code=code)


@dataclass(frozen=True)
class OAuthProfileDTO:
    proveedor: str
    proveedor_uid: str
    email: str
    nombre: str


@dataclass(frozen=True)
class AuthResultDTO:
    usuario: dict
    access_token: str
    refresh_token: str


def serialize_usuario(usuario) -> dict:
    rol_codigo = usuario.rol.codigo
    return {
        "id": usuario.id,
        "email": usuario.email,
        "nombre": usuario.nombre,
        "rol": rol_codigo,
        "permisos": PERMISOS_POR_ROL.get(rol_codigo, []),
    }