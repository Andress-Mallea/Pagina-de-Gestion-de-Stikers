from urllib.parse import urlencode

import requests
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from django.conf import settings
from django.core.cache import cache
from django.db import transaction

from apps.identidad.dtos import (
    AuthResultDTO,
    ExchangeCodeDTO,
    LoginDTO,
    OAuthProfileDTO,
    RegisterDTO,
    serialize_usuario,
)
from apps.identidad.models import IdentidadOAuth, Rol
from apps.identidad.repositories import IdentidadRepository
from common.auth import (
    decode_token,
    issue_access_token,
    issue_ephemeral_token,
    issue_refresh_token,
)
from common.errors import (
    AuthError,
    ConflictError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)


class OAuthProviderClient:
    """Adaptador HTTP para intercambiar códigos OAuth con GitHub y Google."""

    def fetch_github_profile(self, code: str) -> OAuthProfileDTO:
        token_resp = requests.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.GITHUB_REDIRECT_URI,
            },
            timeout=10,
        )
        access_token = token_resp.json().get("access_token") if token_resp.ok else None
        if not access_token:
            raise AuthError("No se pudo validar el código de autorización con GitHub.", "OAUTH_GITHUB_ERROR")

        headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/json"}
        user_resp = requests.get("https://api.github.com/user", headers=headers, timeout=10)
        if not user_resp.ok:
            raise AuthError("No se pudo obtener el perfil de GitHub.", "OAUTH_GITHUB_ERROR")
        user_data = user_resp.json()

        email = user_data.get("email")
        if not email:
            emails_resp = requests.get("https://api.github.com/user/emails", headers=headers, timeout=10)
            if emails_resp.ok:
                verified = [e for e in emails_resp.json() if e.get("verified")]
                primary = next((e for e in verified if e.get("primary")), verified[0] if verified else None)
                email = primary["email"] if primary else None

        if not email:
            raise AuthError("Tu cuenta de GitHub no expone un correo verificado.", "OAUTH_EMAIL_REQUERIDO")

        return OAuthProfileDTO(
            proveedor=IdentidadOAuth.Proveedor.GITHUB,
            proveedor_uid=str(user_data["id"]),
            email=email.strip().lower(),
            nombre=(user_data.get("name") or user_data.get("login") or "Usuario GitHub").strip(),
        )

    def fetch_google_profile(self, code: str) -> OAuthProfileDTO:
        token_resp = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        access_token = token_resp.json().get("access_token") if token_resp.ok else None
        if not access_token:
            raise AuthError("No se pudo validar el código de autorización con Google.", "OAUTH_GOOGLE_ERROR")

        info_resp = requests.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        if not info_resp.ok:
            raise AuthError("No se pudo obtener el perfil de Google.", "OAUTH_GOOGLE_ERROR")
        info = info_resp.json()

        if not info.get("email") or not info.get("email_verified", False):
            raise AuthError("Tu cuenta de Google no tiene un correo verificado.", "OAUTH_EMAIL_REQUERIDO")

        return OAuthProfileDTO(
            proveedor=IdentidadOAuth.Proveedor.GOOGLE,
            proveedor_uid=str(info["sub"]),
            email=info["email"].strip().lower(),
            nombre=(info.get("name") or info["email"].split("@")[0]).strip(),
        )


class AuthService:
    """Casos de uso de autenticación única (contraseña, GitHub y Google OAuth)."""

    def __init__(
        self,
        repo: IdentidadRepository | None = None,
        oauth_client: OAuthProviderClient | None = None,
    ) -> None:
        self.repo = repo or IdentidadRepository()
        self.oauth_client = oauth_client or OAuthProviderClient()
        self.hasher = PasswordHasher()

    def _build_auth_result(self, usuario) -> AuthResultDTO:
        access_token = issue_access_token(
            user_id=usuario.id,
            email=usuario.email,
            rol=usuario.rol.codigo,
            token_version=usuario.token_version,
        )
        refresh_token = issue_refresh_token(
            user_id=usuario.id,
            token_version=usuario.token_version,
        )
        return AuthResultDTO(
            usuario=serialize_usuario(usuario),
            access_token=access_token,
            refresh_token=refresh_token,
        )

    @transaction.atomic
    def register(self, dto: RegisterDTO) -> AuthResultDTO:
        if self.repo.get_user_by_email(dto.email):
            raise ConflictError("Ya existe una cuenta registrada con este correo.", "EMAIL_DUPLICADO", "email")

        rol_cliente = self.repo.get_role_by_code(Rol.Codigo.CLIENTE)
        if not rol_cliente:
            raise NotFoundError("El rol base CLIENTE no está inicializado.", "ROL_NO_INICIALIZADO")

        password_hash = self.hasher.hash(dto.password)
        usuario = self.repo.create_user(
            email=dto.email,
            nombre=dto.nombre,
            rol=rol_cliente,
            password_hash=password_hash,
        )
        return self._build_auth_result(usuario)

    def login(self, dto: LoginDTO, client_ip: str = "unknown") -> AuthResultDTO:
        rate_key = f"auth:login:{client_ip}:{dto.email}"
        attempts = cache.get(rate_key, 0)
        if attempts >= settings.LOGIN_RATE_LIMIT_MAX:
            raise RateLimitError(
                mensaje="Demasiados intentos de inicio de sesión. Intenta nuevamente en un minuto.",
                codigo="LOGIN_RATE_LIMIT",
            )

        usuario = self.repo.get_user_by_email(dto.email)
        if not usuario or not usuario.activo or not usuario.password_hash:
            cache.set(rate_key, attempts + 1, timeout=settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
            raise AuthError("Credenciales inválidas.", "CREDENCIALES_INVALIDAS")

        try:
            self.hasher.verify(usuario.password_hash, dto.password)
        except (VerifyMismatchError, InvalidHashError) as exc:
            cache.set(rate_key, attempts + 1, timeout=settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS)
            raise AuthError("Credenciales inválidas.", "CREDENCIALES_INVALIDAS") from exc

        cache.delete(rate_key)
        return self._build_auth_result(usuario)

    def build_oauth_authorize_url(self, provider: str) -> str:
        provider_upper = provider.upper()
        state = issue_ephemeral_token({"provider": provider_upper}, purpose="oauth_state", ttl_seconds=300)

        if provider_upper == IdentidadOAuth.Proveedor.GITHUB:
            params = urlencode(
                {
                    "client_id": settings.GITHUB_CLIENT_ID,
                    "redirect_uri": settings.GITHUB_REDIRECT_URI,
                    "scope": "read:user user:email",
                    "state": state,
                }
            )
            return f"https://github.com/login/oauth/authorize?{params}"

        if provider_upper == IdentidadOAuth.Proveedor.GOOGLE:
            params = urlencode(
                {
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "response_type": "code",
                    "scope": "openid email profile",
                    "state": state,
                    "access_type": "online",
                }
            )
            return f"https://accounts.google.com/o/oauth2/v2/auth?{params}"

        raise ValidationError("Proveedor OAuth no soportado.", "PROVEEDOR_NO_SOPORTADO", "provider")

    @transaction.atomic
    def handle_oauth_callback(self, provider: str, code: str, state: str) -> str:
        if not code or not state:
            raise ValidationError("Faltan los parámetros code o state del proveedor OAuth.", "OAUTH_PARAMETROS_FALTANTES")

        provider_upper = provider.upper()
        state_payload = decode_token(state, expected_type="oauth_state")
        if state_payload.get("provider") != provider_upper:
            raise AuthError("El parámetro state no coincide con el proveedor OAuth.", "OAUTH_STATE_INVALIDO")

        if provider_upper == IdentidadOAuth.Proveedor.GITHUB:
            profile = self.oauth_client.fetch_github_profile(code)
        elif provider_upper == IdentidadOAuth.Proveedor.GOOGLE:
            profile = self.oauth_client.fetch_google_profile(code)
        else:
            raise ValidationError("Proveedor OAuth no soportado.", "PROVEEDOR_NO_SOPORTADO", "provider")

        identidad = self.repo.get_oauth_identity(profile.proveedor, profile.proveedor_uid)
        if identidad:
            usuario = identidad.usuario
        else:
            usuario = self.repo.get_user_by_email(profile.email)
            if not usuario:
                rol_cliente = self.repo.get_role_by_code(Rol.Codigo.CLIENTE)
                if not rol_cliente:
                    raise NotFoundError("El rol base CLIENTE no está inicializado.", "ROL_NO_INICIALIZADO")
                usuario = self.repo.create_user(
                    email=profile.email,
                    nombre=profile.nombre,
                    rol=rol_cliente,
                    password_hash=None,
                )
            self.repo.create_oauth_identity(usuario, profile.proveedor, profile.proveedor_uid)

        if not usuario.activo:
            raise AuthError("La cuenta de usuario se encuentra inactiva.", "USUARIO_INACTIVO")

        return issue_ephemeral_token({"sub": str(usuario.id)}, purpose="oauth_exchange", ttl_seconds=60)

    def exchange_oauth_code(self, dto: ExchangeCodeDTO) -> AuthResultDTO:
        payload = decode_token(dto.code, expected_type="oauth_exchange")
        jti = payload.get("jti")
        used_key = f"auth:oauth_exchange_used:{jti}"
        if cache.get(used_key):
            raise AuthError("El código de intercambio OAuth ya fue utilizado.", "OAUTH_CODE_USADO")
        cache.set(used_key, True, timeout=120)

        usuario = self.repo.get_user_by_id(int(payload["sub"]))
        if not usuario or not usuario.activo:
            raise AuthError("Usuario no válido o inactivo.", "NO_AUTENTICADO")
        return self._build_auth_result(usuario)

    def refresh_session(self, refresh_token: str) -> AuthResultDTO:
        if not refresh_token:
            raise AuthError("No se encontró cookie de refresh token.", "NO_AUTENTICADO")

        payload = decode_token(refresh_token, expected_type="refresh")
        usuario = self.repo.get_user_by_id(int(payload["sub"]))
        if not usuario or not usuario.activo:
            raise AuthError("Usuario no válido o inactivo.", "NO_AUTENTICADO")

        if int(payload["ver"]) != usuario.token_version:
            raise AuthError("La sesión fue revocada o el rol cambió; inicia sesión nuevamente.", "SESION_REVOCADA")

        return self._build_auth_result(usuario)

    @transaction.atomic
    def logout(self, user_id: int) -> None:
        self.repo.increment_token_version(user_id)

    def get_profile(self, user_id: int) -> dict:
        usuario = self.repo.get_user_by_id(user_id)
        if not usuario or not usuario.activo:
            raise AuthError("Usuario no válido o inactivo.", "NO_AUTENTICADO")
        return serialize_usuario(usuario)