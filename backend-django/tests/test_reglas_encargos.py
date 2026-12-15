import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from apps.catalogo.models import CategoriaProducto, Diseno
from apps.identidad.models import Rol, Usuario
from common.auth import issue_access_token


@pytest.fixture(scope="module")
def rsa_keys_encargos():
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
def setup_jwt_keys_encargos(settings, rsa_keys_encargos):
    priv_pem, pub_pem = rsa_keys_encargos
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
def test_rn12_rechaza_contenido_prohibido_y_devuelve_stock(client):
    leo, h_leo = _crear_usuario_y_header("leo_enc@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    _cli, h_cli = _crear_usuario_y_header("cli_enc@negocio.bo", "Cliente 1", Rol.Codigo.CLIENTE)
    cat = CategoriaProducto.objects.get(codigo=CategoriaProducto.Codigo.ARTE_GRANDE)
    diseno = Diseno.objects.create(
        titulo="Print Dragón Personalizado",
        categoria=cat,
        autor=leo,
        stock_actual=3,
        stock_reservado=0,
    )

    # 1. Etiquetas prohibidas (NSFW, IMPUDICO, VIOLENTO) -> 422 exacto de REGLAS.md
    for etiqueta in ("NSFW", "IMPUDICO", "VIOLENTO"):
        rechazado = client.post(
            "/api/encargos/",
            data=json.dumps(
                {
                    "descripcion": f"Encargo de prueba con etiqueta {etiqueta}",
                    "etiqueta_contenido": etiqueta,
                    "diseno_reservado_id": diseno.id,
                }
            ),
            content_type="application/json",
            **h_cli,
        )
        assert rechazado.status_code == 422
        assert rechazado.json() == {
            "error": {
                "codigo": "CONTENIDO_NO_APTO",
                "mensaje": "El encargo infringe las restricciones del artista (NSFW, impúdico o violento).",
                "campo": "etiqueta_contenido",
            }
        }

    # 2. Encargo APTO -> 201 PENDIENTE (sin descontar stock todavía)
    creado = client.post(
        "/api/encargos/",
        data=json.dumps(
            {
                "descripcion": "Print con marco floral estilo acuarela",
                "etiqueta_contenido": "APTO",
                "diseno_reservado_id": diseno.id,
            }
        ),
        content_type="application/json",
        **h_cli,
    )
    assert creado.status_code == 201
    encargo_id = creado.json()["id"]
    assert creado.json()["estado"] == "PENDIENTE"

    diseno.refresh_from_db()
    assert diseno.stock_reservado == 0

    # 3. PRODUCTOR acepta el encargo -> reserva 1 unidad de stock (stock_reservado 0 -> 1)
    aceptado = client.patch(
        f"/api/encargos/{encargo_id}/estado/",
        data=json.dumps({"estado": "ACEPTADO"}),
        content_type="application/json",
        **h_leo,
    )
    assert aceptado.status_code == 200
    assert aceptado.json()["estado"] == "ACEPTADO"

    diseno.refresh_from_db()
    assert diseno.stock_actual == 3
    assert diseno.stock_reservado == 1

    # 4. Al cancelar el encargo aceptado, el stock reservado vuelve a disponible (1 -> 0)
    cancelado = client.patch(f"/api/encargos/{encargo_id}/cancelar/", **h_cli)
    assert cancelado.status_code == 200
    assert cancelado.json()["estado"] == "CANCELADO"

    diseno.refresh_from_db()
    assert diseno.stock_actual == 3
    assert diseno.stock_reservado == 0

    # Cancelar por segunda vez -> 409 Conflict
    dup_cancel = client.patch(f"/api/encargos/{encargo_id}/cancelar/", **h_cli)
    assert dup_cancel.status_code == 409


@pytest.mark.django_db
def test_rn14_aislamiento_privacidad_encargos_entre_clientes_y_roles(client):
    _leo, h_leo = _crear_usuario_y_header("leo_priv@negocio.bo", "Leonardo", Rol.Codigo.PRODUCTOR)
    _cli1, h_cli1 = _crear_usuario_y_header("cli1_priv@negocio.bo", "Cliente Uno", Rol.Codigo.CLIENTE)
    _cli2, h_cli2 = _crear_usuario_y_header("cli2_priv@negocio.bo", "Cliente Dos", Rol.Codigo.CLIENTE)

    e1 = client.post(
        "/api/encargos/",
        data=json.dumps({"descripcion": "Encargo privado de Cliente Uno", "etiqueta_contenido": "APTO"}),
        content_type="application/json",
        **h_cli1,
    ).json()
    e2 = client.post(
        "/api/encargos/",
        data=json.dumps({"descripcion": "Encargo privado de Cliente Dos", "etiqueta_contenido": "APTO"}),
        content_type="application/json",
        **h_cli2,
    ).json()

    # Cada cliente ve únicamente sus propios encargos en /api/mis-encargos/
    lista_c1 = client.get("/api/mis-encargos/", **h_cli1)
    assert lista_c1.status_code == 200
    assert [e["id"] for e in lista_c1.json()["items"]] == [e1["id"]]

    # Cliente 1 intenta ver detalle o cancelar el encargo de Cliente 2 -> 403 exacto de REGLAS.md
    ver_ajeno = client.get(f"/api/mis-encargos/{e2['id']}/", **h_cli1)
    assert ver_ajeno.status_code == 403
    assert ver_ajeno.json() == {
        "error": {
            "codigo": "ACCESO_PRIVADO_DENEGADO",
            "mensaje": "No tienes permiso para ver o modificar recursos de otro cliente ni datos internos del negocio.",
            "campo": None,
        }
    }

    cancelar_ajeno = client.patch(f"/api/encargos/{e2['id']}/cancelar/", **h_cli1)
    assert cancelar_ajeno.status_code == 403
    assert cancelar_ajeno.json()["error"]["codigo"] == "ACCESO_PRIVADO_DENEGADO"

    # CLIENTE no puede listar todos los encargos internos ni cambiar estado de aprobación -> 403
    assert client.get("/api/encargos/", **h_cli1).status_code == 403
    assert (
        client.patch(
            f"/api/encargos/{e1['id']}/estado/",
            data=json.dumps({"estado": "ACEPTADO"}),
            content_type="application/json",
            **h_cli1,
        ).status_code
        == 403
    )

    # PRODUCTOR sí lista todos los encargos paginados en servidor
    lista_prod = client.get("/api/encargos/?page=1&page_size=10", **h_leo)
    assert lista_prod.status_code == 200
    assert lista_prod.json()["meta"]["total_items"] == 2