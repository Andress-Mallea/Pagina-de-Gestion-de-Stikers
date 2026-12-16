from io import BytesIO
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.catalogo.models import CategoriaProducto, Diseno
from apps.identidad.models import Rol, Usuario
from common.auth import issue_access_token


@pytest.fixture(scope="module")
def rsa_keys_enc():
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
def setup_enc_env(settings, tmp_path, rsa_keys_enc):
    priv_pem, pub_pem = rsa_keys_enc
    settings.JWT_PRIVATE_KEY = priv_pem
    settings.JWT_PUBLIC_KEY = pub_pem
    settings.MEDIA_ROOT = tmp_path


def _crear_png() -> SimpleUploadedFile:
    buf = BytesIO()
    Image.new("RGB", (16, 16), color=(10, 120, 200)).save(buf, format="PNG")
    return SimpleUploadedFile("sticker.png", buf.getvalue(), content_type="image/png")


def _crear_usuario_y_header(email: str, nombre: str, rol_codigo: str) -> tuple[Usuario, dict]:
    rol = Rol.objects.get(codigo=rol_codigo)
    usuario = Usuario.objects.create(email=email, nombre=nombre, rol=rol, activo=True)
    token = issue_access_token(
        user_id=usuario.id,
        email=usuario.email,
        rol=rol.codigo,
        token_version=usuario.token_version,
    )
    return usuario, {"HTTP_AUTHORIZATION": f"Bearer {token}"}


@pytest.mark.django_db
def test_encargo_existente_autogenera_descripcion_y_reserva_devuelve_cantidad(client):
    cli, h_cli = _crear_usuario_y_header("cli_mod@negocio.bo", "Cliente", Rol.Codigo.CLIENTE)
    prod, h_prod = _crear_usuario_y_header("prod_mod@negocio.bo", "Leo", Rol.Codigo.PRODUCTOR)
    cat = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)

    diseno = Diseno.objects.create(
        titulo="Ajolote Pastel",
        categoria=cat,
        autor=prod,
        stock_actual=10,
        stock_reservado=0,
        imagen=_crear_png(),
    )
    diseno_inactivo = Diseno.objects.create(
        titulo="Retirado",
        categoria=cat,
        autor=prod,
        stock_actual=5,
        activo=False,
    )

    # 1. EXISTENTE sin diseno_id -> 400; con diseño inactivo -> 404
    r_sin = client.post(
        "/api/encargos/",
        data=json.dumps({"tipo_encargo": "EXISTENTE", "cantidad": 3}),
        content_type="application/json",
        **h_cli,
    )
    assert r_sin.status_code == 400
    assert r_sin.json()["error"]["campo"] == "diseno_id"

    r_inact = client.post(
        "/api/encargos/",
        data=json.dumps({"tipo_encargo": "EXISTENTE", "diseno_id": diseno_inactivo.id, "cantidad": 2}),
        content_type="application/json",
        **h_cli,
    )
    assert r_inact.status_code == 404
    assert r_inact.json()["error"]["campo"] == "diseno_id"

    # 2. EXISTENTE válido con descripción vacía -> autogenera descripción y expone metadata del diseño
    r_ok = client.post(
        "/api/encargos/",
        data=json.dumps(
            {
                "tipo_encargo": "EXISTENTE",
                "diseno_id": diseno.id,
                "cantidad": 4,
                "descripcion": "",
                "notas": "Laminado brillante",
                "cliente_id": 999999,  # RN-14: debe ignorarse y tomar cli.id del JWT
            }
        ),
        content_type="application/json",
        **h_cli,
    )
    assert r_ok.status_code == 201
    enc = r_ok.json()
    assert enc["cliente_id"] == cli.id
    assert enc["tipo_encargo"] == "EXISTENTE"
    assert enc["cantidad"] == 4
    assert enc["diseno_id"] == diseno.id
    assert enc["diseno_titulo"] == "Ajolote Pastel"
    assert enc["diseno_imagen_url"].startswith("/media/disenos/")
    assert "Ajolote Pastel" in enc["descripcion"]
    assert "Laminado brillante" in enc["descripcion"]

    # 3. Al aceptar reserva 4 unidades (no 1 fijo)
    r_acc = client.patch(
        f"/api/encargos/{enc['id']}/estado/",
        data=json.dumps({"estado": "ACEPTADO"}),
        content_type="application/json",
        **h_prod,
    )
    assert r_acc.status_code == 200
    diseno.refresh_from_db()
    assert diseno.stock_reservado == 4

    # 4. Otro encargo por 7 unidades falla al aceptar porque solo quedan 6 disponibles (10 - 4)
    r_big = client.post(
        "/api/encargos/",
        data=json.dumps({"tipo_encargo": "EXISTENTE", "diseno_id": diseno.id, "cantidad": 7}),
        content_type="application/json",
        **h_cli,
    )
    assert r_big.status_code == 201
    r_fail = client.patch(
        f"/api/encargos/{r_big.json()['id']}/estado/",
        data=json.dumps({"estado": "ACEPTADO"}),
        content_type="application/json",
        **h_prod,
    )
    assert r_fail.status_code == 422
    assert r_fail.json()["error"]["codigo"] == "STOCK_INSUFICIENTE"

    # 5. Al cancelar el encargo aceptado, devuelve las 4 unidades reservadas
    r_can = client.patch(f"/api/encargos/{enc['id']}/cancelar/", **h_cli)
    assert r_can.status_code == 200
    diseno.refresh_from_db()
    assert diseno.stock_reservado == 0


@pytest.mark.django_db
def test_encargo_nuevo_mantiene_rn12_y_serializa_en_mis_encargos(client):
    _cli, h_cli = _crear_usuario_y_header("cli_rn12@negocio.bo", "Cliente 2", Rol.Codigo.CLIENTE)

    # RN-12 rechaza contenido no apto con 422
    r_nsfw = client.post(
        "/api/encargos/",
        data=json.dumps(
            {
                "tipo_encargo": "NUEVO",
                "descripcion": "Diseño personalizado prohibido",
                "etiqueta_contenido": "NSFW",
                "cantidad": 2,
            }
        ),
        content_type="application/json",
        **h_cli,
    )
    assert r_nsfw.status_code == 422
    assert r_nsfw.json()["error"]["codigo"] == "CONTENIDO_NO_APTO"

    # Alta válida NUEVO
    r_ok = client.post(
        "/api/encargos/",
        data=json.dumps(
            {
                "tipo_encargo": "NUEVO",
                "titulo": "Perrito Espacial",
                "descripcion": "Ilustración chibi con casco astronauta",
                "etiqueta_contenido": "APTO",
                "cantidad": 3,
            }
        ),
        content_type="application/json",
        **h_cli,
    )
    assert r_ok.status_code == 201

    r_list = client.get("/api/mis-encargos/", **h_cli)
    assert r_list.status_code == 200
    item = r_list.json()["items"][0]
    assert item["tipo_encargo"] == "NUEVO"
    assert item["cantidad"] == 3
    assert item["diseno_id"] is None
    assert item["diseno_titulo"] is None
    assert item["diseno_imagen_url"] is None