from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import jwt
import pytest
import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from flask import g, jsonify

from app import create_app
from app.common.auth import requires_auth
from app.common.django_client import DjangoInventoryClient
from app.common.errors import AppError, BusinessRuleError, NotFoundError


@pytest.fixture(scope="module")
def rsa_pair():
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


def _sign_token(priv_pem: str, *, rol="CAJERA", token_type="access", exp_delta_seconds=600) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "iss": "http://localhost:8000",
        "aud": "stickers-ferias-api",
        "sub": "42",
        "email": "camille@negocio.bo",
        "rol": rol,
        "ver": 1,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=exp_delta_seconds)).timestamp()),
    }
    return jwt.encode(payload, priv_pem, algorithm="RS256")


@pytest.fixture()
def auth_client(rsa_pair):
    _priv_pem, pub_pem = rsa_pair
    test_app = create_app(
        {
            "TESTING": True,
            "JWT_PUBLIC_KEY": pub_pem,
            "JWT_ISSUER": "http://localhost:8000",
            "JWT_AUDIENCE": "stickers-ferias-api",
        }
    )

    @test_app.get("/api/_test/solo-cajera")
    @requires_auth("CAJERA")
    def solo_cajera():
        return jsonify(
            {
                "id": g.auth_user.id,
                "email": g.auth_user.email,
                "rol": g.auth_user.rol,
            }
        ), 200

    @test_app.get("/api/_test/cualquier-autenticado")
    @requires_auth()
    def cualquier_autenticado():
        return jsonify({"rol": g.auth_user.rol}), 200

    return test_app.test_client()


def test_flask_acepta_token_rs256_y_valida_roles(auth_client, rsa_pair):
    priv_pem, _ = rsa_pair
    token_cajera = _sign_token(priv_pem, rol="CAJERA")

    resp = auth_client.get(
        "/api/_test/solo-cajera",
        headers={"Authorization": f"Bearer {token_cajera}"},
    )
    assert resp.status_code == 200
    assert resp.get_json() == {
        "id": 42,
        "email": "camille@negocio.bo",
        "rol": "CAJERA",
    }

    # Rol distinto (CLIENTE) recibe 403 con contrato REGLAS.md
    token_cliente = _sign_token(priv_pem, rol="CLIENTE")
    resp_403 = auth_client.get(
        "/api/_test/solo-cajera",
        headers={"Authorization": f"Bearer {token_cliente}"},
    )
    assert resp_403.status_code == 403
    assert resp_403.get_json()["error"]["codigo"] == "ROL_NO_AUTORIZADO"

    # Mismo token de CLIENTE sí accede a ruta abierta a cualquier rol autenticado
    resp_ok = auth_client.get(
        "/api/_test/cualquier-autenticado",
        headers={"Authorization": f"Bearer {token_cliente}"},
    )
    assert resp_ok.status_code == 200
    assert resp_ok.get_json() == {"rol": "CLIENTE"}


def test_flask_rechaza_401_sin_token_expirado_refresh_o_firma_ajena(auth_client, rsa_pair):
    priv_pem, _ = rsa_pair

    # 1. Sin header Authorization -> 401
    r_missing = auth_client.get("/api/_test/solo-cajera")
    assert r_missing.status_code == 401
    assert r_missing.get_json()["error"]["codigo"] == "NO_AUTENTICADO"

    # 2. Token expirado -> 401 TOKEN_EXPIRADO
    expired = _sign_token(priv_pem, exp_delta_seconds=-30)
    r_exp = auth_client.get(
        "/api/_test/solo-cajera",
        headers={"Authorization": f"Bearer {expired}"},
    )
    assert r_exp.status_code == 401
    assert r_exp.get_json()["error"]["codigo"] == "TOKEN_EXPIRADO"

    # 3. Refresh token usado como access token -> 401 TOKEN_INVALIDO
    refresh_token = _sign_token(priv_pem, token_type="refresh")
    r_ref = auth_client.get(
        "/api/_test/solo-cajera",
        headers={"Authorization": f"Bearer {refresh_token}"},
    )
    assert r_ref.status_code == 401
    assert r_ref.get_json()["error"]["codigo"] == "TOKEN_INVALIDO"

    # 4. Token firmado con otra llave privada (forjado) -> 401 TOKEN_INVALIDO
    otra_llave = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("utf-8")
    forged = _sign_token(otra_llave, rol="CAJERA")
    r_forged = auth_client.get(
        "/api/_test/solo-cajera",
        headers={"Authorization": f"Bearer {forged}"},
    )
    assert r_forged.status_code == 401
    assert r_forged.get_json()["error"]["codigo"] == "TOKEN_INVALIDO"


def test_django_inventory_client_traduce_errores_de_dominio(monkeypatch):
    client = DjangoInventoryClient("http://backend-django:8000", "secreto-test")

    # Caso 200 OK
    resp_ok = MagicMock(status_code=200)
    resp_ok.json.return_value = {"diseno_id": 7, "stock_actual": 10}
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: resp_ok)
    assert client.apply_stock_movement("DESCONTAR_REGALO", 7, 1)["stock_actual"] == 10

    # Caso 422 desde Django -> BusinessRuleError en Flask preservando código y campo
    resp_422 = MagicMock(status_code=422)
    resp_422.json.return_value = {
        "error": {
            "codigo": "STOCK_REGALO_INSUFICIENTE",
            "mensaje": "No hay stock del sticker promocional.",
            "campo": "sticker_regalo_id",
        }
    }
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: resp_422)
    with pytest.raises(BusinessRuleError) as exc_422:
        client.apply_stock_movement("DESCONTAR_REGALO", 7, 1)
    assert exc_422.value.codigo == "STOCK_REGALO_INSUFICIENTE"
    assert exc_422.value.campo == "sticker_regalo_id"

    # Caso 404 -> NotFoundError
    resp_404 = MagicMock(status_code=404)
    resp_404.json.return_value = {"error": {"codigo": "DISENO_NO_ENCONTRADO", "mensaje": "No existe.", "campo": None}}
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: resp_404)
    with pytest.raises(NotFoundError):
        client.apply_stock_movement("BLOQUEAR_RESERVA", 999, 1)

    # Caso fallo de red -> AppError
    def _boom(*args, **kwargs):
        raise requests.ConnectionError("django caido")

    monkeypatch.setattr(requests, "post", _boom)
    with pytest.raises(AppError) as exc_net:
        client.apply_stock_movement("LIBERAR_RESERVA", 7, 1)
    assert exc_net.value.codigo == "ERROR_COMUNICACION_INVENTARIO"