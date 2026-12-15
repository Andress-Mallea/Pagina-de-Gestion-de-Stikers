import json
from urllib.parse import parse_qs, urlparse

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.cache import cache
from django.http import HttpRequest, JsonResponse

from apps.identidad import views as identidad_views
from apps.identidad.dtos import OAuthProfileDTO
from apps.identidad.models import IdentidadOAuth, Rol, Usuario
from apps.identidad.services import AuthService
from common.auth import decode_token, issue_access_token, require_roles
from common.errors import AuthError, ForbiddenError


@pytest.fixture(scope="module")
def rsa_keys():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("utf-8")
    pub_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return priv_pem, pub_pem


@pytest.fixture(autouse=True)
def configure_jwt_and_cache(settings, rsa_keys):
    priv_pem, pub_pem = rsa_keys
    settings.JWT_PRIVATE_KEY = priv_pem
    settings.JWT_PUBLIC_KEY = pub_pem
    settings.LOGIN_RATE_LIMIT_MAX = 5
    cache.clear()


class FakeOAuthClient:
    def fetch_github_profile(self, code: str) -> OAuthProfileDTO:
        return OAuthProfileDTO(
            proveedor=IdentidadOAuth.Proveedor.GITHUB,
            proveedor_uid="gh-1001",
            email="leo@negocio.bo",
            nombre="Leonardo Mallea",
        )

    def fetch_google_profile(self, code: str) -> OAuthProfileDTO:
        return OAuthProfileDTO(
            proveedor=IdentidadOAuth.Proveedor.GOOGLE,
            proveedor_uid="gg-2002",
            email="leo@negocio.bo",
            nombre="Leonardo Google",
        )


@pytest.mark.django_db
def test_registro_login_y_me_con_argon2_y_rs256(client):
    resp = client.post(
        "/api/auth/register",
        data=json.dumps({"email": "camille@negocio.bo", "nombre": "Camille", "password": "Password123!"}),
        content_type="application/json",
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["usuario"]["rol"] == "CLIENTE"
    assert "password_hash" not in data["usuario"]
    assert "refresh_token" in resp.cookies

    payload = decode_token(data["access_token"], expected_type="access")
    assert payload["email"] == "camille@negocio.bo"
    assert payload["rol"] == "CLIENTE"

    # Correo duplicado -> 409
    dup = client.post(
        "/api/auth/register",
        data=json.dumps({"email": "camille@negocio.bo", "nombre": "Camille", "password": "Password123!"}),
        content_type="application/json",
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["codigo"] == "EMAIL_DUPLICADO"

    # Login válido -> 200 y acceso a /me
    login = client.post(
        "/api/auth/login",
        data=json.dumps({"email": "camille@negocio.bo", "password": "Password123!"}),
        content_type="application/json",
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/auth/me", HTTP_AUTHORIZATION=f"Bearer {token}")
    assert me.status_code == 200
    assert me.json()["email"] == "camille@negocio.bo"
    assert "comprobantes:propios" in me.json()["permisos"]


@pytest.mark.django_db
def test_login_invalido_y_rate_limiting_429(client):
    client.post(
        "/api/auth/register",
        data=json.dumps({"email": "cliente@negocio.bo", "nombre": "Cliente", "password": "Password123!"}),
        content_type="application/json",
    )

    for _ in range(5):
        resp = client.post(
            "/api/auth/login",
            data=json.dumps({"email": "cliente@negocio.bo", "password": "incorrecta"}),
            content_type="application/json",
        )
        assert resp.status_code == 401

    bloqueado = client.post(
        "/api/auth/login",
        data=json.dumps({"email": "cliente@negocio.bo", "password": "Password123!"}),
        content_type="application/json",
    )
    assert bloqueado.status_code == 429
    assert bloqueado.json()["error"]["codigo"] == "LOGIN_RATE_LIMIT"


@pytest.mark.django_db
def test_oauth_github_y_google_vinculan_misma_cuenta_y_codigo_un_solo_uso(client, monkeypatch):
    monkeypatch.setattr(
        identidad_views,
        "get_auth_service",
        lambda: AuthService(oauth_client=FakeOAuthClient()),
    )

    # 1. Flujo GitHub OAuth
    gh_init = client.get("/api/auth/oauth/github/login")
    assert gh_init.status_code == 302
    state_gh = parse_qs(urlparse(gh_init["Location"]).query)["state"][0]

    gh_cb = client.get(f"/api/auth/oauth/github/callback?code=gh_code&state={state_gh}")
    assert gh_cb.status_code == 302
    exchange_code = parse_qs(urlparse(gh_cb["Location"]).query)["code"][0]

    ex = client.post(
        "/api/auth/oauth/exchange",
        data=json.dumps({"code": exchange_code}),
        content_type="application/json",
    )
    assert ex.status_code == 200
    assert ex.json()["usuario"]["email"] == "leo@negocio.bo"

    # Reutilizar exchange_code debe fallar con 401
    ex_retry = client.post(
        "/api/auth/oauth/exchange",
        data=json.dumps({"code": exchange_code}),
        content_type="application/json",
    )
    assert ex_retry.status_code == 401
    assert ex_retry.json()["error"]["codigo"] == "OAUTH_CODE_USADO"

    # 2. Flujo Google OAuth con el mismo email vincula a la misma fila de Usuario
    gg_init = client.get("/api/auth/oauth/google/login")
    assert gg_init.status_code == 302
    state_gg = parse_qs(urlparse(gg_init["Location"]).query)["state"][0]

    gg_cb = client.get(f"/api/auth/oauth/google/callback?code=gg_code&state={state_gg}")
    assert gg_cb.status_code == 302
    assert Usuario.objects.filter(email="leo@negocio.bo").count() == 1
    assert IdentidadOAuth.objects.filter(usuario__email="leo@negocio.bo").count() == 2


@pytest.mark.django_db
def test_refresh_refleja_cambio_de_rol_y_logout_revoca_sesion(client):
    reg = client.post(
        "/api/auth/register",
        data=json.dumps({"email": "andres@negocio.bo", "nombre": "Andres", "password": "Password123!"}),
        content_type="application/json",
    )
    user_id = reg.json()["usuario"]["id"]
    token = reg.json()["access_token"]

    # Cambio de rol por negocio (sin revocar aún) y refresh
    rol_gestor = Rol.objects.get(codigo=Rol.Codigo.GESTOR_INVENTARIO)
    Usuario.objects.filter(id=user_id).update(rol=rol_gestor)

    refreshed = client.post("/api/auth/refresh")
    assert refreshed.status_code == 200
    assert refreshed.json()["usuario"]["rol"] == "GESTOR_INVENTARIO"

    # Logout incrementa token_version e invalida el refresh_token anterior
    out = client.post("/api/auth/logout", HTTP_AUTHORIZATION=f"Bearer {token}")
    assert out.status_code == 204

    retry_refresh = client.post("/api/auth/refresh")
    assert retry_refresh.status_code == 401


@pytest.mark.django_db
def test_autorizacion_401_vs_403_por_rol(client):
    # Sin token -> 401
    resp_401 = client.get("/api/auth/me")
    assert resp_401.status_code == 401
    assert resp_401.json()["error"]["codigo"] == "NO_AUTENTICADO"

    # Decorador @require_roles diferencia 401 vs 403
    @require_roles("ADMIN")
    def vista_solo_admin(request):
        return JsonResponse({"ok": True})

    req_sin_token = HttpRequest()
    with pytest.raises(AuthError):
        vista_solo_admin(req_sin_token)

    token_cliente = issue_access_token(user_id=99, email="c@x.bo", rol="CLIENTE", token_version=1)
    req_cliente = HttpRequest()
    req_cliente.META["HTTP_AUTHORIZATION"] = f"Bearer {token_cliente}"
    with pytest.raises(ForbiddenError) as exc_info:
        vista_solo_admin(req_cliente)
    assert exc_info.value.status_code == 403
    assert exc_info.value.codigo == "ROL_NO_AUTORIZADO"

    token_admin = issue_access_token(user_id=1, email="a@x.bo", rol="ADMIN", token_version=1)
    req_admin = HttpRequest()
    req_admin.META["HTTP_AUTHORIZATION"] = f"Bearer {token_admin}"
    ok_resp = vista_solo_admin(req_admin)
    assert ok_resp.status_code == 200