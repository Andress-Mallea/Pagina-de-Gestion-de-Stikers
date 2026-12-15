import json
from datetime import date
from decimal import Decimal

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.db import connection

from apps.catalogo.models import CategoriaProducto, Diseno
from apps.identidad.models import IdentidadOAuth, Rol, Usuario
from apps.inventario.models import ConteoFeria, Merma
from common.auth import issue_access_token


@pytest.fixture(scope="module")
def rsa_keys_admin():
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
def setup_jwt_keys_admin(settings, rsa_keys_admin):
    priv_pem, pub_pem = rsa_keys_admin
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


def _insertar_feria_ops(nombre: str) -> int:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO ops.ferias (nombre, ciudad, fecha_inicio, fecha_fin, estado)
            VALUES (%s, 'Santa Cruz', %s, %s, 'LIQUIDADA')
            RETURNING id
            """,
            [nombre, date(2026, 11, 10), date(2026, 11, 11)],
        )
        return cursor.fetchone()[0]


@pytest.mark.django_db
def test_admin_inventario_ranking_agrega_ventas_y_mermas_sin_duplicar(client):
    _admin, h_admin = _crear_usuario_y_header("admin1@negocio.bo", "Admin", Rol.Codigo.ADMIN)
    leo, _h_leo = _crear_usuario_y_header("leo_adm@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    andres, _h_and = _crear_usuario_y_header("and_adm@negocio.bo", "Andres", Rol.Codigo.GESTOR_INVENTARIO)

    cat_stk = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.STICKER_REGULAR)
    cat_pin = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.PIN)

    d_top = Diseno.objects.create(
        titulo="Gato Estelar",
        categoria=cat_stk,
        autor=leo,
        tipo_demanda=Diseno.TipoDemanda.FAVORITO,
        stock_actual=4,
        stock_minimo=15,
        es_pieza_clave=True,
    )
    d_mid = Diseno.objects.create(
        titulo="Pin Galaxia",
        categoria=cat_pin,
        autor=leo,
        tipo_demanda=Diseno.TipoDemanda.REGULAR,
        stock_actual=10,
        stock_minimo=6,
    )

    f1 = _insertar_feria_ops("Feria 1")
    f2 = _insertar_feria_ops("Feria 2")

    # 2 conteos + 2 mermas sobre el mismo diseño: las subconsultas evitan producto cartesiano
    ConteoFeria.objects.create(feria_id=f1, diseno=d_top, gestor=andres, cantidad_inicial=20, reimpresiones_intermedias=5, cantidad_final=7)  # 18
    ConteoFeria.objects.create(feria_id=f2, diseno=d_top, gestor=andres, cantidad_inicial=15, reimpresiones_intermedias=0, cantidad_final=5)  # 10 -> total 28
    Merma.objects.create(diseno=d_top, gestor=andres, cantidad=2, tipo_resolucion="PRECIO_BS1", precio_liquidacion=Decimal("1.00"))
    Merma.objects.create(diseno=d_top, gestor=andres, cantidad=1, tipo_resolucion="BAJA_VENDIDO", precio_liquidacion=Decimal("0.00"))  # total 3

    ConteoFeria.objects.create(feria_id=f1, diseno=d_mid, gestor=andres, cantidad_inicial=10, reimpresiones_intermedias=0, cantidad_final=4)  # 6

    resp = client.get("/api/admin/inventario-ranking/?page=1&page_size=10&sort=unidades_vendidas&order=desc", **h_admin)
    assert resp.status_code == 200
    body = resp.json()
    assert body["meta"]["total_items"] == 2
    assert body["resumen"] == {
        "total_disenos": 2,
        "disenos_bajo_minimo": 1,
        "stock_actual_total": 14,
        "stock_reservado_total": 0,
        "unidades_vendidas_total": 34,
        "unidades_merma_total": 3,
    }

    primero = body["items"][0]
    assert primero["diseno_id"] == d_top.id
    assert primero["unidades_vendidas"] == 28
    assert primero["unidades_merma"] == 3
    assert primero["bajo_minimo"] is True
    assert primero["deficit"] == 11

    # Filtro servidor bajo_minimo=true devuelve solo d_top
    solo_alertas = client.get("/api/admin/inventario-ranking/?bajo_minimo=true", **h_admin)
    assert solo_alertas.status_code == 200
    assert [i["diseno_id"] for i in solo_alertas.json()["items"]] == [d_top.id]


@pytest.mark.django_db
def test_admin_gestiona_usuarios_roles_e_incrementa_token_version(client):
    admin, h_admin = _crear_usuario_y_header("admin2@negocio.bo", "Admin", Rol.Codigo.ADMIN)
    objetivo, _h_obj = _crear_usuario_y_header("nuevo@negocio.bo", "Ayudante", Rol.Codigo.CLIENTE)
    IdentidadOAuth.objects.create(usuario=objetivo, proveedor=IdentidadOAuth.Proveedor.GITHUB, proveedor_uid="gh-777")

    # 1. Listar roles disponibles
    r_roles = client.get("/api/admin/roles/", **h_admin)
    assert r_roles.status_code == 200
    assert len(r_roles.json()["items"]) == 5

    # 2. Listar usuarios filtrando por rol=CLIENTE y búsqueda q
    r_list = client.get("/api/admin/usuarios/?rol=CLIENTE&q=ayudante", **h_admin)
    assert r_list.status_code == 200
    assert r_list.json()["meta"]["total_items"] == 1
    assert r_list.json()["items"][0]["proveedores_oauth"] == ["GITHUB"]
    ver_inicial = r_list.json()["items"][0]["token_version"]

    # 3. Cambiar rol a CAJERA incrementa token_version
    r_patch = client.patch(
        f"/api/admin/usuarios/{objetivo.id}/",
        data=json.dumps({"rol": "CAJERA"}),
        content_type="application/json",
        **h_admin,
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["rol"] == "CAJERA"
    assert r_patch.json()["token_version"] == ver_inicial + 1

    # 4. ADMIN no puede quitarse su propio rol ADMIN ni desactivarse -> 422
    r_auto_rol = client.patch(
        f"/api/admin/usuarios/{admin.id}/",
        data=json.dumps({"rol": "CLIENTE"}),
        content_type="application/json",
        **h_admin,
    )
    assert r_auto_rol.status_code == 422
    assert r_auto_rol.json()["error"]["codigo"] == "AUTO_MODIFICACION_ADMIN_PROHIBIDA"

    r_auto_off = client.patch(
        f"/api/admin/usuarios/{admin.id}/",
        data=json.dumps({"activo": False}),
        content_type="application/json",
        **h_admin,
    )
    assert r_auto_off.status_code == 422
    assert r_auto_off.json()["error"]["codigo"] == "AUTO_MODIFICACION_ADMIN_PROHIBIDA"


@pytest.mark.django_db
def test_rutas_admin_django_rechazan_401_sin_token_y_403_otros_roles(client):
    _caj, h_caj = _crear_usuario_y_header("caj_adm@negocio.bo", "Camille", Rol.Codigo.CAJERA)
    _prod, h_prod = _crear_usuario_y_header("prod_adm@negocio.bo", "Leo", Rol.Codigo.PRODUCTOR)
    _gest, h_gest = _crear_usuario_y_header("gest_adm@negocio.bo", "Andres", Rol.Codigo.GESTOR_INVENTARIO)
    cli, h_cli = _crear_usuario_y_header("cli_adm@negocio.bo", "Cliente", Rol.Codigo.CLIENTE)

    rutas = [
        "/api/admin/inventario-ranking/",
        "/api/admin/roles/",
        "/api/admin/usuarios/",
    ]
    for ruta in rutas:
        assert client.get(ruta).status_code == 401
        for header in (h_caj, h_prod, h_gest, h_cli):
            resp = client.get(ruta, **header)
            assert resp.status_code == 403
            assert resp.json()["error"]["codigo"] == "ROL_NO_AUTORIZADO"

    # PATCH /api/admin/usuarios/{id}/ también bloqueado para no-ADMIN
    r_patch_403 = client.patch(
        f"/api/admin/usuarios/{cli.id}/",
        data=json.dumps({"rol": "ADMIN"}),
        content_type="application/json",
        **h_caj,
    )
    assert r_patch_403.status_code == 403