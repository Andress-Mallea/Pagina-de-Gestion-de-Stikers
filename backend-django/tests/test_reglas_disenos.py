import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from apps.catalogo.models import CategoriaProducto, Diseno
from apps.identidad.models import Rol, Usuario
from common.auth import issue_access_token
from io import BytesIO
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image


def _crear_png_file(nombre: str = "test.png") -> SimpleUploadedFile:
    buf = BytesIO()
    Image.new("RGB", (16, 16), color=(80, 140, 220)).save(buf, format="PNG")
    return SimpleUploadedFile(nombre, buf.getvalue(), content_type="image/png")

@pytest.fixture(scope="module")
def rsa_keys_disenos():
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
def setup_jwt_keys(settings, rsa_keys_disenos):
    priv_pem, pub_pem = rsa_keys_disenos
    settings.JWT_PRIVATE_KEY = priv_pem
    settings.JWT_PUBLIC_KEY = pub_pem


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
def test_rn01_permite_edicion_con_consentimiento_y_bloquea_al_revocar(client, settings, tmp_path):
    leonardo, h_leo = _crear_usuario_y_header("leonardo@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    _andres, h_andres = _crear_usuario_y_header("andres@negocio.bo", "Andres", Rol.Codigo.GESTOR_INVENTARIO)
    _admin, h_admin = _crear_usuario_y_header("admin@negocio.bo", "Admin", Rol.Codigo.ADMIN)
    cat_sticker = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)
    settings.MEDIA_ROOT = tmp_path
    creado = client.post(
        "/api/disenos/",
        data={
            "titulo": "Gato Samurái",
            "categoria_id": str(cat_sticker.id),
            "tipo_demanda": "FAVORITO",
            "stock_actual": "12",
            "es_pieza_clave": "true",
            "imagen": _crear_png_file("gato.png"),
        },
        **h_leo,
    )
    assert creado.status_code == 201
    diseno_id = creado.json()["id"]
    assert creado.json()["autor"]["id"] == leonardo.id
    assert creado.json()["stock_minimo"] == 15  # default FAVORITO pieza clave (RN-07)

    # Otro hermano (GESTOR_INVENTARIO) sin consentimiento -> 403 exacto de REGLAS.md
    patch_ajeno = client.patch(
        f"/api/disenos/{diseno_id}/",
        data=json.dumps({"titulo": "Cambio no autorizado"}),
        content_type="application/json",
        **h_andres,
    )
    assert patch_ajeno.status_code == 403
    assert patch_ajeno.json() == {
        "error": {
            "codigo": "AUTORIA_SIN_CONSENTIMIENTO",
            "mensaje": "Solo el autor o alguien con su consentimiento explícito puede modificar este diseño.",
            "campo": "autor_id",
        }
    }

    # Baja ajena también bloqueada con 403
    del_ajeno = client.delete(f"/api/disenos/{diseno_id}/", **h_andres)
    assert del_ajeno.status_code == 403
    assert del_ajeno.json()["error"]["codigo"] == "AUTORIA_SIN_CONSENTIMIENTO"

    # Incluso ADMIN no reemplaza la autoría sin consentimiento (README.md / RN-01)
    patch_admin = client.patch(
        f"/api/disenos/{diseno_id}/",
        data=json.dumps({"titulo": "Admin editando arte ajeno"}),
        content_type="application/json",
        **h_admin,
    )
    assert patch_admin.status_code == 403
    assert patch_admin.json()["error"]["codigo"] == "AUTORIA_SIN_CONSENTIMIENTO"


@pytest.mark.django_db
def test_rn01_permite_edicion_con_consentimiento_y_bloquea_al_revocar(client, settings, tmp_path):
    _leonardo, h_leo = _crear_usuario_y_header("leonardo2@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    andres, h_andres = _crear_usuario_y_header("andres2@negocio.bo", "Andres", Rol.Codigo.GESTOR_INVENTARIO)
    cat = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)
    settings.MEDIA_ROOT = tmp_path
    creado = client.post(
        "/api/disenos/",
        data={
            "titulo": "Zorro Espacial",
            "categoria_id": str(cat.id),
            "stock_actual": "8",
            "imagen": _crear_png_file("zorro.png"),
        },
        **h_leo,
    )
    diseno_id = creado.json()["id"]

    # Solo el autor puede otorgar consentimiento
    intento_ajeno = client.post(
        f"/api/disenos/{diseno_id}/consentimientos/",
        data=json.dumps({"beneficiario_id": andres.id}),
        content_type="application/json",
        **h_andres,
    )
    assert intento_ajeno.status_code == 403

    # Autor otorga consentimiento -> 201
    consent = client.post(
        f"/api/disenos/{diseno_id}/consentimientos/",
        data=json.dumps({"beneficiario_id": andres.id}),
        content_type="application/json",
        **h_leo,
    )
    assert consent.status_code == 201
    consent_id = consent.json()["id"]

    # Consentimiento duplicado -> 409
    dup = client.post(
        f"/api/disenos/{diseno_id}/consentimientos/",
        data=json.dumps({"beneficiario_id": andres.id}),
        content_type="application/json",
        **h_leo,
    )
    assert dup.status_code == 409

    # Ahora Andrés sí puede editar el diseño
    edit_ok = client.patch(
        f"/api/disenos/{diseno_id}/",
        data=json.dumps({"titulo": "Zorro Espacial v2"}),
        content_type="application/json",
        **h_andres,
    )
    assert edit_ok.status_code == 200
    assert edit_ok.json()["titulo"] == "Zorro Espacial v2"

    # Autor revoca el consentimiento -> 204
    rev = client.delete(f"/api/disenos/{diseno_id}/consentimientos/{consent_id}/", **h_leo)
    assert rev.status_code == 204

    # Tras revocar, Andrés vuelve a recibir 403
    edit_blocked = client.patch(
        f"/api/disenos/{diseno_id}/",
        data=json.dumps({"titulo": "Zorro v3"}),
        content_type="application/json",
        **h_andres,
    )
    assert edit_blocked.status_code == 403
    assert edit_blocked.json()["error"]["codigo"] == "AUTORIA_SIN_CONSENTIMIENTO"


@pytest.mark.django_db
def test_crud_disenos_paginacion_filtros_y_orden_servidor(client):
    leo, h_leo = _crear_usuario_y_header("leo3@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    andres, _h_andres = _crear_usuario_y_header("andres3@negocio.bo", "Andres", Rol.Codigo.GESTOR_INVENTARIO)
    cat_pin = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.PIN)
    cat_sticker = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)

    Diseno.objects.create(titulo="Alpha Pin", categoria=cat_pin, autor=leo, stock_actual=2, stock_minimo=6)
    Diseno.objects.create(titulo="Beta Sticker", categoria=cat_sticker, autor=leo, stock_actual=15, stock_minimo=6)
    Diseno.objects.create(titulo="Gamma Sticker", categoria=cat_sticker, autor=andres, stock_actual=1, stock_minimo=6)

    # Paginación + orden ascendente por título
    resp = client.get("/api/disenos/?page=1&page_size=2&sort=titulo&order=asc", **h_leo)
    assert resp.status_code == 200
    body = resp.json()
    assert body["meta"]["total_items"] == 3
    assert body["meta"]["total_pages"] == 2
    assert [i["titulo"] for i in body["items"]] == ["Alpha Pin", "Beta Sticker"]

    # Filtro por bajo_minimo=true y autor_id
    resp_alert = client.get(f"/api/disenos/?bajo_minimo=true&autor_id={leo.id}", **h_leo)
    assert resp_alert.status_code == 200
    assert [i["titulo"] for i in resp_alert.json()["items"]] == ["Alpha Pin"]

    # Campo de orden inválido -> 400
    resp_bad = client.get("/api/disenos/?sort=campo_invalido", **h_leo)
    assert resp_bad.status_code == 400

    # Baja lógica por el propio autor -> 204 y desaparece del listado activo por defecto
    d_alpha = Diseno.objects.get(titulo="Alpha Pin")
    del_ok = client.delete(f"/api/disenos/{d_alpha.id}/", **h_leo)
    assert del_ok.status_code == 204
    resp_after = client.get("/api/disenos/", **h_leo)
    assert resp_after.json()["meta"]["total_items"] == 2


@pytest.mark.django_db
def test_catalogo_publico_oculta_stock_interno_y_bloquea_roles_no_autorizados(client):
    leo, _h_leo = _crear_usuario_y_header("leo4@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    _cliente, h_cli = _crear_usuario_y_header("cli@negocio.bo", "Cliente", Rol.Codigo.CLIENTE)
    _cajera, h_caj = _crear_usuario_y_header("caj@negocio.bo", "Camille", Rol.Codigo.CAJERA)
    cat = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.ARTE_GRANDE)

    Diseno.objects.create(titulo="Dragón Andino", categoria=cat, autor=leo, stock_actual=5, stock_reservado=1)

    # Catálogo público accesible sin revelar stock interno exacto (RN-14)
    pub = client.get("/api/catalogo/?categoria=ARTE_GRANDE&solo_disponibles=true")
    assert pub.status_code == 200
    data = pub.json()
    assert len(data["items"]) == 1
    item = data["items"][0]
    assert item["disponible"] is True
    assert item["categoria"]["precio_unitario"] == "30.00"
    assert "stock_actual" not in item
    assert "stock_minimo" not in item
    assert "NSFW" in data["reglas_contenido"]["etiquetas_prohibidas"]

    # CLIENTE y CAJERA bloqueados con 403 en gestión interna de diseños
    assert client.get("/api/disenos/", **h_cli).status_code == 403
    assert client.post("/api/disenos/", data=json.dumps({}), content_type="application/json", **h_caj).status_code == 403


@pytest.mark.django_db
def test_actualizar_precio_categoria_dinamicamente(client):
    _cajera, h_caj = _crear_usuario_y_header("caj2@negocio.bo", "Camille", Rol.Codigo.CAJERA)
    _prod, h_prod = _crear_usuario_y_header("prod2@negocio.bo", "Leo", Rol.Codigo.PRODUCTOR)

    cats = client.get("/api/categorias/")
    assert cats.status_code == 200
    por_codigo = {c["codigo"]: c for c in cats.json()["items"]}
    assert por_codigo["LLAVERO"]["precio_unitario"] == "20.00"
    assert por_codigo["ARTE_GRANDE"]["precio_unitario"] == "30.00"

    arte_id = por_codigo["ARTE_GRANDE"]["id"]

    # PRODUCTOR no puede modificar precios de venta -> 403
    r_403 = client.patch(
        f"/api/categorias/{arte_id}/",
        data=json.dumps({"precio_unitario": "35.00"}),
        content_type="application/json",
        **h_prod,
    )
    assert r_403.status_code == 403

    # CAJERA sí puede actualizar precio cuando varían en feria -> 200
    r_200 = client.patch(
        f"/api/categorias/{arte_id}/",
        data=json.dumps({"precio_unitario": "32.50"}),
        content_type="application/json",
        **h_caj,
    )
    assert r_200.status_code == 200
    assert r_200.json()["precio_unitario"] == "32.50"

    # Precio <= 0 -> 400
    r_400 = client.patch(
        f"/api/categorias/{arte_id}/",
        data=json.dumps({"precio_unitario": "0"}),
        content_type="application/json",
        **h_caj,
    )
    assert r_400.status_code == 400