import json
from datetime import date, timedelta

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.db import connection

from apps.catalogo.models import CategoriaProducto, Diseno
from apps.identidad.models import Rol, Usuario
from common.auth import issue_access_token


@pytest.fixture(scope="module")
def rsa_keys_produccion():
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
def setup_jwt_keys_produccion(settings, rsa_keys_produccion):
    priv_pem, pub_pem = rsa_keys_produccion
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


def _insertar_feria_ops(nombre: str, fecha_inicio: date, fecha_fin: date) -> int:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO ops.ferias (nombre, ciudad, fecha_inicio, fecha_fin, estado)
            VALUES (%s, 'Santa Cruz', %s, %s, 'CONFIRMADA')
            RETURNING id
            """,
            [nombre, fecha_inicio, fecha_fin],
        )
        return cursor.fetchone()[0]


@pytest.mark.django_db
def test_rn02_rechaza_pedido_fuera_de_plazo(client):
    _leo, h_leo = _crear_usuario_y_header("leo_prod@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    _cajera, h_caj = _crear_usuario_y_header("cam_prod@negocio.bo", "Camille", Rol.Codigo.CAJERA)

    fecha_feria = date(2027, 2, 15)
    feria_id = _insertar_feria_ops("Feria Arte Febrero", fecha_feria, fecha_feria + timedelta(days=1))

    cat_pin = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.PIN)
    cat_llavero = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.LLAVERO)
    cat_arte = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.ARTE_GRANDE)
    cat_sticker = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)

    # 1. PIN con 29 días de anticipación (< 30) -> 422 exacto de REGLAS.md
    pin_tarde = client.post(
        "/api/pedidos-proveedor/",
        data=json.dumps(
            {
                "feria_id": feria_id,
                "categoria_id": cat_pin.id,
                "cantidad": 50,
                "fecha_pedido": (fecha_feria - timedelta(days=29)).isoformat(),
            }
        ),
        content_type="application/json",
        **h_leo,
    )
    assert pin_tarde.status_code == 422
    assert pin_tarde.json() == {
        "error": {
            "codigo": "PLAZO_PROVEEDOR_VENCIDO",
            "mensaje": "El pedido incumple el plazo mínimo previo a la feria para esta categoría.",
            "campo": "fecha_pedido",
        }
    }

    # 2. LLAVERO con exactamente 30 días -> 201 OK
    llavero_ok = client.post(
        "/api/pedidos-proveedor/",
        data=json.dumps(
            {
                "feria_id": feria_id,
                "categoria_id": cat_llavero.id,
                "cantidad": 40,
                "fecha_pedido": (fecha_feria - timedelta(days=30)).isoformat(),
            }
        ),
        content_type="application/json",
        **h_leo,
    )
    assert llavero_ok.status_code == 201
    assert llavero_ok.json()["dias_anticipacion"] == 30

    # 3. ARTE_GRANDE con 6 días (< 7) -> 422; con 7 días -> 201
    arte_tarde = client.post(
        "/api/pedidos-proveedor/",
        data=json.dumps(
            {
                "feria_id": feria_id,
                "categoria_id": cat_arte.id,
                "cantidad": 15,
                "fecha_pedido": (fecha_feria - timedelta(days=6)).isoformat(),
            }
        ),
        content_type="application/json",
        **h_leo,
    )
    assert arte_tarde.status_code == 422
    assert arte_tarde.json()["error"]["codigo"] == "PLAZO_PROVEEDOR_VENCIDO"

    arte_ok = client.post(
        "/api/pedidos-proveedor/",
        data=json.dumps(
            {
                "feria_id": feria_id,
                "categoria_id": cat_arte.id,
                "cantidad": 15,
                "fecha_pedido": (fecha_feria - timedelta(days=7)).isoformat(),
            }
        ),
        content_type="application/json",
        **h_leo,
    )
    assert arte_ok.status_code == 201

    # 4. Categoría de producción casera (STICKER_REGULAR) -> 422
    sticker_no_prov = client.post(
        "/api/pedidos-proveedor/",
        data=json.dumps(
            {
                "feria_id": feria_id,
                "categoria_id": cat_sticker.id,
                "cantidad": 10,
                "fecha_pedido": (fecha_feria - timedelta(days=40)).isoformat(),
            }
        ),
        content_type="application/json",
        **h_leo,
    )
    assert sticker_no_prov.status_code == 422
    assert sticker_no_prov.json()["error"]["codigo"] == "CATEGORIA_NO_PROVEEDOR"

    # 5. CAJERA bloqueada con 403
    caj_403 = client.post(
        "/api/pedidos-proveedor/",
        data=json.dumps({"feria_id": feria_id, "categoria_id": cat_arte.id, "cantidad": 5}),
        content_type="application/json",
        **h_caj,
    )
    assert caj_403.status_code == 403


@pytest.mark.django_db
def test_rn07_valida_limites_lote_regular_y_favorito(client):
    leo, h_leo = _crear_usuario_y_header("leo_lote@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    _gestor, h_gestor = _crear_usuario_y_header("andres_lote@negocio.bo", "Andres", Rol.Codigo.GESTOR_INVENTARIO)
    cat = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)

    diseno_reg = Diseno.objects.create(
        titulo="Sticker Regular",
        categoria=cat,
        autor=leo,
        tipo_demanda=Diseno.TipoDemanda.REGULAR,
        stock_actual=2,
        stock_minimo=6,
    )
    diseno_fav = Diseno.objects.create(
        titulo="Sticker Favorito Clave",
        categoria=cat,
        autor=leo,
        tipo_demanda=Diseno.TipoDemanda.FAVORITO,
        stock_actual=5,
        stock_minimo=15,
        es_pieza_clave=True,
    )

    # 1. REGULAR > 9 -> 422 exacto de REGLAS.md
    reg_excede = client.post(
        "/api/lotes-impresion/",
        data=json.dumps({"diseno_id": diseno_reg.id, "cantidad": 10, "fecha_lote": "2026-12-14"}),
        content_type="application/json",
        **h_leo,
    )
    assert reg_excede.status_code == 422
    assert reg_excede.json() == {
        "error": {
            "codigo": "LOTE_FUERA_DE_LIMITE",
            "mensaje": "La cantidad del lote excede el máximo permitido para esta categoría.",
            "campo": "cantidad",
        }
    }

    # 2. REGULAR == 9 -> 201 e incrementa stock_actual (2 + 9 = 11 >= 6)
    reg_ok = client.post(
        "/api/lotes-impresion/",
        data=json.dumps({"diseno_id": diseno_reg.id, "cantidad": 9, "fecha_lote": "2026-12-14"}),
        content_type="application/json",
        **h_leo,
    )
    assert reg_ok.status_code == 201
    assert reg_ok.json()["diseno"]["stock_actual"] == 11
    assert reg_ok.json()["diseno"]["bajo_minimo"] is False

    # 3. FAVORITO > 30 -> 422
    fav_excede = client.post(
        "/api/lotes-impresion/",
        data=json.dumps({"diseno_id": diseno_fav.id, "cantidad": 31, "fecha_lote": "2026-12-14"}),
        content_type="application/json",
        **h_leo,
    )
    assert fav_excede.status_code == 422
    assert fav_excede.json()["error"]["codigo"] == "LOTE_FUERA_DE_LIMITE"

    # 4. Alertas de stock bajo mínimo muestran solo diseno_fav (5 < 15) con déficit 10
    alertas = client.get("/api/inventario/alertas/", **h_gestor)
    assert alertas.status_code == 200
    items = alertas.json()["items"]
    assert len(items) == 1
    assert items[0]["diseno_id"] == diseno_fav.id
    assert items[0]["deficit"] == 10

    # 5. FAVORITO == 30 -> 201 e incrementa stock (5 + 30 = 35), limpiando la alerta
    fav_ok = client.post(
        "/api/lotes-impresion/",
        data=json.dumps({"diseno_id": diseno_fav.id, "cantidad": 30, "fecha_lote": "2026-12-14"}),
        content_type="application/json",
        **h_leo,
    )
    assert fav_ok.status_code == 201
    assert fav_ok.json()["diseno"]["stock_actual"] == 35

    alertas_post = client.get("/api/inventario/alertas/", **h_leo)
    assert alertas_post.json()["meta"]["total_items"] == 0

    # 6. GESTOR_INVENTARIO no puede crear lotes de impresión -> 403
    lote_403 = client.post(
        "/api/lotes-impresion/",
        data=json.dumps({"diseno_id": diseno_reg.id, "cantidad": 5}),
        content_type="application/json",
        **h_gestor,
    )
    assert lote_403.status_code == 403