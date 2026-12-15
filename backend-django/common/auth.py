from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path
from uuid import uuid4

import jwt
from django.conf import settings

from common.errors import AppError, AuthError, ForbiddenError


@dataclass(frozen=True)
class AuthUser:
    id: int
    email: str
    rol: str
    token_version: int


def _load_private_key() -> str:
    inline = getattr(settings, "JWT_PRIVATE_KEY", None)
    if inline:
        return inline
    path = Path(settings.JWT_PRIVATE_KEY_PATH)
    if not path.is_file():
        raise AppError("Clave privada JWT RS256 no configurada en el servidor.", "JWT_KEY_MISSING")
    return path.read_text(encoding="utf-8")


def _load_public_key() -> str:
    inline = getattr(settings, "JWT_PUBLIC_KEY", None)
    if inline:
        return inline
    path = Path(settings.JWT_PUBLIC_KEY_PATH)
    if not path.is_file():
        raise AppError("Clave pública JWT RS256 no configurada en el servidor.", "JWT_KEY_MISSING")
    return path.read_text(encoding="utf-8")


def issue_access_token(user_id: int, email: str, rol: str, token_version: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "sub": str(user_id),
        "email": email,
        "rol": rol,
        "ver": token_version,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.JWT_ACCESS_TTL_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, _load_private_key(), algorithm="RS256")


def issue_refresh_token(user_id: int, token_version: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "sub": str(user_id),
        "ver": token_version,
        "type": "refresh",
        "jti": str(uuid4()),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=settings.JWT_REFRESH_TTL_DAYS)).timestamp()),
    }
    return jwt.encode(payload, _load_private_key(), algorithm="RS256")


def issue_ephemeral_token(extra_claims: dict, purpose: str, ttl_seconds: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "type": purpose,
        "jti": str(uuid4()),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
        **extra_claims,
    }
    return jwt.encode(payload, _load_private_key(), algorithm="RS256")


def decode_token(token: str, expected_type: str = "access") -> dict:
    try:
        payload = jwt.decode(
            token,
            _load_public_key(),
            algorithms=["RS256"],
            audience=settings.JWT_AUDIENCE,
            issuer=settings.JWT_ISSUER,
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthError("El token de sesión ha expirado.", "TOKEN_EXPIRADO") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthError("Token de autenticación inválido.", "TOKEN_INVALIDO") from exc

    if payload.get("type") != expected_type:
        raise AuthError("Tipo de token inválido para esta operación.", "TOKEN_INVALIDO")
    return payload


def extract_bearer_token(request) -> str:
    auth_header = request.META.get("HTTP_AUTHORIZATION", "")
    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise AuthError("Se requiere cabecera Authorization: Bearer <token>.", "NO_AUTENTICADO")
    return parts[1]


def require_roles(*allowed_roles: str):
    """Valida JWT RS256 (401) y verifica rol permitido (403)."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            token = extract_bearer_token(request)
            payload = decode_token(token, expected_type="access")
            auth_user = AuthUser(
                id=int(payload["sub"]),
                email=payload["email"],
                rol=payload["rol"],
                token_version=int(payload["ver"]),
            )
            if allowed_roles and auth_user.rol not in allowed_roles:
                raise ForbiddenError(
                    mensaje="Tu rol no tiene permisos para acceder a este recurso.",
                    codigo="ROL_NO_AUTORIZADO",
                )
            request.auth_user = auth_user
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def require_internal_secret(view_func):
    """Protege endpoints internos consumidos exclusivamente por Flask."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        provided = request.META.get("HTTP_X_INTERNAL_SECRET", "")
        if not provided or provided != settings.INTERNAL_API_SECRET:
            raise AuthError("Credencial interna inválida.", "SECRETO_INTERNO_INVALIDO")
        return view_func(request, *args, **kwargs)

    return wrapper