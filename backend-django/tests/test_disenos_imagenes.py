from io import BytesIO
import json
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT, encode_multipart
from PIL import Image

from apps.catalogo.models import CategoriaProducto, Diseno
from apps.identidad.models import Rol, Usuario
from common.auth import issue_access_token


@pytest.fixture(scope="module")
def rsa_keys_img():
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
def setup_media_and_jwt(settings, tmp_path, rsa_keys_img):
    priv_pem, pub_pem = rsa_keys_img
    settings.JWT_PRIVATE_KEY = priv_pem
    settings.JWT_PUBLIC_KEY = pub_pem
    settings.MEDIA_ROOT = tmp_path


def _crear_png_bytes(color=(120, 40, 200)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (32, 32), color=color).save(buf, format="PNG")
    return buf.getvalue()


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
def test_post_diseno_exige_imagen_valida_y_expone_imagen_url(client):
    _prod, h_prod = _crear_usuario_y_header("prod_img@negocio.bo", "Leo", Rol.Codigo.PRODUCTOR)
    cat = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)

    # 1. Sin imagen -> 400 IMAGEN_REQUERIDA
    r_sin = client.post(
        "/api/disenos/",
        data=json.dumps({"titulo": "Sin Foto", "categoria_id": cat.id}),
        content_type="application/json",
        **h_prod,
    )
    assert r_sin.status_code == 400
    assert r_sin.json()["error"]["codigo"] == "IMAGEN_REQUERIDA"
    assert r_sin.json()["error"]["campo"] == "imagen"

    # 2. MIME prohibido (PDF) -> 400 IMAGEN_TIPO_INVALIDO
    f_pdf = SimpleUploadedFile("doc.pdf", b"%PDF-1.4", content_type="application/pdf")
    r_mime = client.post(
        "/api/disenos/",
        data={"titulo": "Con PDF", "categoria_id": str(cat.id), "imagen": f_pdf},
        **h_prod,
    )
    assert r_mime.status_code == 400
    assert r_mime.json()["error"]["codigo"] == "IMAGEN_TIPO_INVALIDO"
    assert r_mime.json()["error"]["campo"] == "imagen"

    # 3. Imagen > 5 MB -> 400 IMAGEN_DEMASIADO_GRANDE
    f_big = SimpleUploadedFile("big.png", b"0" * (5 * 1024 * 1024 + 10), content_type="image/png")
    r_big = client.post(
        "/api/disenos/",
        data={"titulo": "Pesado", "categoria_id": str(cat.id), "imagen": f_big},
        **h_prod,
    )
    assert r_big.status_code == 400
    assert r_big.json()["error"]["codigo"] == "IMAGEN_DEMASIADO_GRANDE"

    # 4. PNG válido -> 201 y aparece imagen_url en /api/disenos/ y /api/catalogo/
    f_ok = SimpleUploadedFile("gato.png", _crear_png_bytes(), content_type="image/png")
    r_ok = client.post(
        "/api/disenos/",
        data={"titulo": "Gato Neon", "categoria_id": str(cat.id), "stock_actual": "10", "imagen": f_ok},
        **h_prod,
    )
    assert r_ok.status_code == 201
    created = r_ok.json()
    assert created["imagen_url"].startswith("/media/disenos/")

    r_cat = client.get("/api/catalogo/?q=Gato%20Neon")
    assert r_cat.status_code == 200
    assert r_cat.json()["items"][0]["imagen_url"] == created["imagen_url"]

    # 5. Diseño legado sin imagen (100k seed) serializa imagen_url: None sin error
    Diseno.objects.create(titulo="Legacy 100k", categoria=cat, autor=_prod, stock_actual=5)
    r_leg = client.get("/api/catalogo/?q=Legacy%20100k")
    assert r_leg.status_code == 200
    assert r_leg.json()["items"][0]["imagen_url"] is None


@pytest.mark.django_db
def test_patch_diseno_conserva_o_reemplaza_imagen_y_respeta_rn01(client):
    autor, h_autor = _crear_usuario_y_header("autor_img@negocio.bo", "Leo", Rol.Codigo.PRODUCTOR)
    _otro, h_otro = _crear_usuario_y_header("otro_img@negocio.bo", "Andres", Rol.Codigo.GESTOR_INVENTARIO)
    cat = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)

    f1 = SimpleUploadedFile("v1.png", _crear_png_bytes((255, 0, 0)), content_type="image/png")
    r_create = client.post(
        "/api/disenos/",
        data={"titulo": "Zorro V1", "categoria_id": str(cat.id), "imagen": f1},
        **h_autor,
    )
    assert r_create.status_code == 201
    diseno_id = r_create.json()["id"]
    url_v1 = r_create.json()["imagen_url"]

    # 1. PATCH JSON sin imagen -> conserva url_v1
    r_json = client.patch(
        f"/api/disenos/{diseno_id}/",
        data=json.dumps({"titulo": "Zorro V1 Editado"}),
        content_type="application/json",
        **h_autor,
    )
    assert r_json.status_code == 200
    assert r_json.json()["imagen_url"] == url_v1

    # 2. RN-01: otro usuario sin consentimiento NO puede reemplazar la imagen -> 403
    # 2. RN-01: otro usuario sin consentimiento NO puede reemplazar la imagen -> 403
    f2 = SimpleUploadedFile("v2.png", _crear_png_bytes((0, 255, 0)), content_type="image/png")
    body_mp = encode_multipart(BOUNDARY, {"titulo": "Hack", "imagen": f2})
    r_403 = client.patch(
        f"/api/disenos/{diseno_id}/",
        data=body_mp,
        content_type=MULTIPART_CONTENT,
        **h_otro,
    )
    assert r_403.status_code == 403

    # 3. Autor reemplaza la imagen vía PATCH multipart -> 200 y nueva URL
    f3 = SimpleUploadedFile("v3.png", _crear_png_bytes((0, 0, 255)), content_type="image/png")
    body_mp_ok = encode_multipart(BOUNDARY, {"titulo": "Zorro V3", "imagen": f3})
    r_v3 = client.patch(
        f"/api/disenos/{diseno_id}/",
        data=body_mp_ok,
        content_type=MULTIPART_CONTENT,
        **h_autor,
    )
    assert r_v3.status_code == 200
    assert r_v3.json()["titulo"] == "Zorro V3"
    assert r_v3.json()["imagen_url"] != url_v1
    assert r_v3.json()["imagen_url"].startswith("/media/disenos/")