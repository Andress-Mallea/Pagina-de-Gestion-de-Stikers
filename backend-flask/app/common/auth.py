from dataclasses import dataclass
from functools import wraps
from pathlib import Path

import jwt
from flask import current_app, g, request

from app.common.errors import AppError, AuthError, ForbiddenError


@dataclass(frozen=True)
class AuthUser:
    id: int
    email: str
    rol: str
    token_version: int


def _load_public_key() -> str:
    inline = current_app.config.get("JWT_PUBLIC_KEY")
    if inline:
        return inline
    path = Path(current_app.config["JWT_PUBLIC_KEY_PATH"])
    if not path.is_file():
        raise AppError(
            "Clave pública JWT RS256 no configurada en Flask.",
            "JWT_PUBLIC_KEY_MISSING",
        )
    return path.read_text(encoding="utf-8")


def decode_access_token(
    token: str,
    public_key: str,
    issuer: str,
    audience: str,
) -> AuthUser:
    """Función pura de verificación RS256 (sin dependencia de request/Flask)."""
    try:
        payload = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            audience=audience,
            issuer=issuer,
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("El token de sesión ha expirado.", "TOKEN_EXPIRADO") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError("Token de autenticación inválido.", "TOKEN_INVALIDO") from exc

    if payload.get("type") != "access":
        raise AuthError("Tipo de token inválido para esta operación.", "TOKEN_INVALIDO")

    try:
        return AuthUser(
            id=int(payload["sub"]),
            email=str(payload["email"]),
            rol=str(payload["rol"]),
            token_version=int(payload["ver"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise AuthError("El token no contiene los claims obligatorios.", "TOKEN_INVALIDO") from exc


def extract_bearer_token() -> str:
    auth_header = request.headers.get("Authorization", "")
    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise AuthError("Se requiere cabecera Authorization: Bearer <token>.", "NO_AUTENTICADO")
    return parts[1]


def requires_auth(*allowed_roles: str):
    """Valida JWT RS256 emitido por Django (401) y verifica rol autorizado (403)."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            token = extract_bearer_token()
            auth_user = decode_access_token(
                token=token,
                public_key=_load_public_key(),
                issuer=current_app.config["JWT_ISSUER"],
                audience=current_app.config["JWT_AUDIENCE"],
            )
            if allowed_roles and auth_user.rol not in allowed_roles:
                raise ForbiddenError(
                    mensaje="Tu rol no tiene permisos para acceder a este recurso.",
                    codigo="ROL_NO_AUTORIZADO",
                )
            g.auth_user = auth_user
            return view_func(*args, **kwargs)

        return wrapper

    return decorator