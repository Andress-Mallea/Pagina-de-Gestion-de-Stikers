import json
from datetime import date

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.db import connection

from apps.catalogo.models import CategoriaProducto, Diseno
from apps.identidad.models import Rol, Usuario
from common.auth import issue_access_token


@pytest.fixture(scope="module")
def rsa_keys_inventario():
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
def setup_jwt_keys_inventario(settings, rsa_keys_inventario):
    priv_pem, pub_pem = rsa_keys_inventario
    settings.JWT_PRIVATE_KEY = priv_pem
    settings.JWT_PUBLIC_KEY = pub_pem
    settings.INTERNAL_API_SECRET = "secreto-interno-test"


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


def _insertar_feria_ops(nombre: str) -> int:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO ops.ferias (nombre, ciudad, fecha_inicio, fecha_fin, estado)
            VALUES (%s, 'Santa Cruz', %s, %s, 'EN_CURSO')
            RETURNING id
            """,
            [nombre, date(2026, 12, 20), date(2026, 12, 21)],
        )
        return cursor.fetchone()[0]


@pytest.mark.django_db
def test_rn11_bloquea_venta_arte_danado_y_desc_excesivo(client):
    leo, _h_leo = _crear_usuario_y_header("leo_inv@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    _gestor, h_gestor = _crear_usuario_y_header("andres_inv@negocio.bo", "Andres", Rol.Codigo.GESTOR_INVENTARIO)
    _cajera, h_caj = _crear_usuario_y_header("cam_inv@negocio.bo", "Camille", Rol.Codigo.CAJERA)

    cat_sticker = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)
    cat_pin = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.PIN)
    cat_arte = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.ARTE_GRANDE)

    d_sticker = Diseno.objects.create(titulo="Sticker Gato", categoria=cat_sticker, autor=leo, stock_actual=10)
    d_pin = Diseno.objects.create(titulo="Pin Luna", categoria=cat_pin, autor=leo, stock_actual=10)
    d_arte = Diseno.objects.create(titulo="Print Dragón", categoria=cat_arte, autor=leo, stock_actual=5)

    # 1. ARTE_GRANDE con DESCUENTO -> 422 exacto de REGLAS.md
    arte_desc = client.post(
        "/api/mermas/",
        data=json.dumps(
            {
                "diseno_id": d_arte.id,
                "cantidad": 1,
                "tipo_resolucion": "DESCUENTO",
                "descuento_porcentaje": "30",
            }
        ),
        content_type="application/json",
        **h_gestor,
    )
    assert arte_desc.status_code == 422
    assert arte_desc.json() == {
        "error": {
            "codigo": "MERMA_NO_VENDIBLE",
            "mensaje": "Un arte dañado no puede venderse con descuento ni excederse el 80% en pines/llaveros.",
            "campo": "tipo_resolucion",
        }
    }

    # 2. ARTE_GRANDE como PERDIDA -> 201 OK y descuenta stock_actual (5 -> 4)
    arte_ok = client.post(
        "/api/mermas/",
        data=json.dumps({"diseno_id": d_arte.id, "cantidad": 1, "tipo_resolucion": "PERDIDA"}),
        content_type="application/json",
        **h_gestor,
    )
    assert arte_ok.status_code == 201
    assert arte_ok.json()["precio_liquidacion"] == "0.00"
    assert arte_ok.json()["diseno"]["stock_actual"] == 4

    # 3. PIN con descuento > 80% (85%) -> 422 MERMA_NO_VENDIBLE
    pin_exceso = client.post(
        "/api/mermas/",
        data=json.dumps(
            {
                "diseno_id": d_pin.id,
                "cantidad": 2,
                "tipo_resolucion": "DESCUENTO",
                "descuento_porcentaje": "85",
            }
        ),
        content_type="application/json",
        **h_gestor,
    )
    assert pin_exceso.status_code == 422
    assert pin_exceso.json()["error"]["codigo"] == "MERMA_NO_VENDIBLE"

    # 4. PIN con descuento 80% sobre Bs 15.00 -> precio_liquidacion Bs 3.00 (201)
    pin_ok = client.post(
        "/api/mermas/",
        data=json.dumps(
            {
                "diseno_id": d_pin.id,
                "cantidad": 2,
                "tipo_resolucion": "DESCUENTO",
                "descuento_porcentaje": "80",
            }
        ),
        content_type="application/json",
        **h_gestor,
    )
    assert pin_ok.status_code == 201
    assert pin_ok.json()["precio_liquidacion"] == "3.00"
    assert pin_ok.json()["diseno"]["stock_actual"] == 8

    # 5. STICKER vendible -> PRECIO_BS1 (Bs 1.00) y no vendible -> BAJA_VENDIDO (Bs 0.00)
    stk_bs1 = client.post(
        "/api/mermas/",
        data=json.dumps({"diseno_id": d_sticker.id, "cantidad": 3, "tipo_resolucion": "PRECIO_BS1"}),
        content_type="application/json",
        **h_gestor,
    )
    assert stk_bs1.status_code == 201
    assert stk_bs1.json()["precio_liquidacion"] == "1.00"
    assert stk_bs1.json()["diseno"]["stock_actual"] == 7

    stk_baja = client.post(
        "/api/mermas/",
        data=json.dumps({"diseno_id": d_sticker.id, "cantidad": 2, "tipo_resolucion": "BAJA_VENDIDO"}),
        content_type="application/json",
        **h_gestor,
    )
    assert stk_baja.status_code == 201
    assert stk_baja.json()["diseno"]["stock_actual"] == 5

    # 6. CAJERA no puede registrar mermas -> 403
    caj_403 = client.post(
        "/api/mermas/",
        data=json.dumps({"diseno_id": d_sticker.id, "cantidad": 1, "tipo_resolucion": "PRECIO_BS1"}),
        content_type="application/json",
        **h_caj,
    )
    assert caj_403.status_code == 403


@pytest.mark.django_db
def test_rn13_rechaza_sobrante_imposible_post_feria(client):
    leo, _h_leo = _crear_usuario_y_header("leo_cnt@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    _gestor, h_gestor = _crear_usuario_y_header("andres_cnt@negocio.bo", "Andres", Rol.Codigo.GESTOR_INVENTARIO)
    _cajera, h_caj = _crear_usuario_y_header("cam_cnt@negocio.bo", "Camille", Rol.Codigo.CAJERA)

    feria_id = _insertar_feria_ops("Feria Conteo Post")
    cat = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)
    diseno = Diseno.objects.create(titulo="Sticker Conteo", categoria=cat, autor=leo, stock_actual=20)

    # 1. Sobrante imposible directo en POST (final 16 > inicial 10 + reimpresiones 5) -> 422 exacto de REGLAS.md
    invalido = client.post(
        f"/api/ferias/{feria_id}/conteos/",
        data=json.dumps(
            {
                "diseno_id": diseno.id,
                "cantidad_inicial": 10,
                "reimpresiones_intermedias": 5,
                "cantidad_final": 16,
            }
        ),
        content_type="application/json",
        **h_gestor,
    )
    assert invalido.status_code == 422
    assert invalido.json() == {
        "error": {
            "codigo": "CONTEO_FINAL_EXCEDE_INICIAL",
            "mensaje": "El conteo final no puede superar el stock inicial más las reimpresiones.",
            "campo": "cantidad_final",
        }
    }

    # 2. Registro inicial pre-feria (sin cantidad_final todavía) -> 201
    creado = client.post(
        f"/api/ferias/{feria_id}/conteos/",
        data=json.dumps({"diseno_id": diseno.id, "cantidad_inicial": 20}),
        content_type="application/json",
        **h_gestor,
    )
    assert creado.status_code == 201
    conteo_id = creado.json()["id"]
    assert creado.json()["unidades_vendidas_calculadas"] is None

    # Conteo duplicado para misma feria y diseño -> 409 Conflict
    dup = client.post(
        f"/api/ferias/{feria_id}/conteos/",
        data=json.dumps({"diseno_id": diseno.id, "cantidad_inicial": 20}),
        content_type="application/json",
        **h_gestor,
    )
    assert dup.status_code == 409

    # 3. Cierre post-feria imposible en PATCH (final 26 > 20 + 5) -> 422
    patch_bad = client.patch(
        f"/api/ferias/{feria_id}/conteos/{conteo_id}/",
        data=json.dumps({"reimpresiones_intermedias": 5, "cantidad_final": 26}),
        content_type="application/json",
        **h_gestor,
    )
    assert patch_bad.status_code == 422
    assert patch_bad.json()["error"]["codigo"] == "CONTEO_FINAL_EXCEDE_INICIAL"

    # 4. Cierre post-feria válido (20 + 5 - 8 = 17 vendidas) -> 200
    patch_ok = client.patch(
        f"/api/ferias/{feria_id}/conteos/{conteo_id}/",
        data=json.dumps({"reimpresiones_intermedias": 5, "cantidad_final": 8}),
        content_type="application/json",
        **h_gestor,
    )
    assert patch_ok.status_code == 200
    assert patch_ok.json()["unidades_vendidas_calculadas"] == 17

    # 5. CAJERA bloqueada con 403 en conteos de inventario
    assert client.get(f"/api/ferias/{feria_id}/conteos/", **h_caj).status_code == 403


@pytest.mark.django_db
def test_endpoint_interno_movimientos_stock_para_flask(client):
    leo, _h_leo = _crear_usuario_y_header("leo_int@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    cat = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)
    diseno = Diseno.objects.create(titulo="Sticker Regalo", categoria=cat, autor=leo, stock_actual=2, stock_reservado=0)
    h_secret = {"HTTP_X_INTERNAL_SECRET": "secreto-interno-test"}

    # Sin secreto interno -> 401
    sin_secret = client.post(
        "/api/internal/inventario/movimientos/",
        data=json.dumps({"operacion": "DESCONTAR_REGALO", "diseno_id": diseno.id, "cantidad": 1}),
        content_type="application/json",
    )
    assert sin_secret.status_code == 401

    # BLOQUEAR_RESERVA de 1 unidad -> stock_actual=2, stock_reservado=1, disponible=1
    r_bloq = client.post(
        "/api/internal/inventario/movimientos/",
        data=json.dumps({"operacion": "BLOQUEAR_RESERVA", "diseno_id": diseno.id, "cantidad": 1}),
        content_type="application/json",
        **h_secret,
    )
    assert r_bloq.status_code == 200
    assert r_bloq.json()["stock_disponible"] == 1

    # Intentar bloquear 2 unidades adicionales (solo hay 1 disponible y 1 reservada) -> 422 STOCK_BLOQUEADO_RESERVA
    r_bloq_fail = client.post(
        "/api/internal/inventario/movimientos/",
        data=json.dumps({"operacion": "BLOQUEAR_RESERVA", "diseno_id": diseno.id, "cantidad": 2}),
        content_type="application/json",
        **h_secret,
    )
    assert r_bloq_fail.status_code == 422
    assert r_bloq_fail.json()["error"]["codigo"] == "STOCK_BLOQUEADO_RESERVA"

    # DESCONTAR_REGALO de 1 unidad -> stock_actual=1, stock_reservado=1, disponible=0
    r_reg = client.post(
        "/api/internal/inventario/movimientos/",
        data=json.dumps({"operacion": "DESCONTAR_REGALO", "diseno_id": diseno.id, "cantidad": 1}),
        content_type="application/json",
        **h_secret,
    )
    assert r_reg.status_code == 200
    assert r_reg.json()["stock_disponible"] == 0

    # DESCONTAR_REGALO sin stock disponible -> 422 STOCK_REGALO_INSUFICIENTE (RN-06)
    r_reg_fail = client.post(
        "/api/internal/inventario/movimientos/",
        data=json.dumps({"operacion": "DESCONTAR_REGALO", "diseno_id": diseno.id, "cantidad": 1}),
        content_type="application/json",
        **h_secret,
    )
    assert r_reg_fail.status_code == 422
    assert r_reg_fail.json()["error"]["codigo"] == "STOCK_REGALO_INSUFICIENTE"

    # LIBERAR_RESERVA + REINGRESAR restauran stock
    r_lib = client.post(
        "/api/internal/inventario/movimientos/",
        data=json.dumps({"operacion": "LIBERAR_RESERVA", "diseno_id": diseno.id, "cantidad": 1}),
        content_type="application/json",
        **h_secret,
    )
    assert r_lib.status_code == 200
    assert r_lib.json()["stock_reservado"] == 0

    r_reing = client.post(
        "/api/internal/inventario/movimientos/",
        data=json.dumps({"operacion": "REINGRESAR", "diseno_id": diseno.id, "cantidad": 1}),
        content_type="application/json",
        **h_secret,
    )
    assert r_reing.status_code == 200
    assert r_reing.json()["stock_actual"] == 2