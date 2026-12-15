import os
from datetime import datetime, timedelta, timezone

import jwt
import psycopg2
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from sqlalchemy import text

from app import create_app
from app.extensions import db


def _ensure_test_database(test_db_name: str) -> str:
    user = os.getenv("POSTGRES_USER", "stickers_app")
    password = os.getenv("POSTGRES_PASSWORD", "cambia_esta_clave_en_local")
    host = os.getenv("POSTGRES_HOST", "db")
    port = os.getenv("POSTGRES_PORT", "5432")

    conn = psycopg2.connect(dbname="postgres", user=user, password=password, host=host, port=port)
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (test_db_name,))
        if not cur.fetchone():
            cur.execute(f'CREATE DATABASE "{test_db_name}"')
    conn.close()

    return f"postgresql://{user}:{password}@{host}:{port}/{test_db_name}"


@pytest.fixture(scope="session")
def test_rsa_keys():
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


@pytest.fixture(scope="session")
def app(test_rsa_keys):
    _priv_pem, pub_pem = test_rsa_keys
    test_db_uri = _ensure_test_database("test_stickers_flask")
    flask_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": test_db_uri,
            "JWT_PUBLIC_KEY": pub_pem,
            "JWT_ISSUER": "http://localhost:8000",
            "JWT_AUDIENCE": "stickers-ferias-api",
        }
    )

    with flask_app.app_context():
        db.session.execute(text("DROP SCHEMA IF EXISTS ops CASCADE"))
        db.session.execute(text("DROP SCHEMA IF EXISTS core CASCADE"))
        db.session.execute(text("CREATE SCHEMA core"))
        db.session.execute(text("CREATE SCHEMA ops"))
        db.session.commit()
        db.create_all()
        db.session.execute(
            text(
                "INSERT INTO core.usuarios (id, email, nombre) VALUES "
                "(1, 'admin@negocio.bo', 'Admin'), "
                "(10, 'camille@negocio.bo', 'Camille'), "
                "(11, 'leonardo@negocio.bo', 'Leonardo'), "
                "(12, 'andres@negocio.bo', 'Andres'), "
                "(20, 'cliente1@negocio.bo', 'Cliente Uno'), "
                "(21, 'cliente2@negocio.bo', 'Cliente Dos')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO ops.tipos_gasto (codigo, nombre) VALUES "
                "('STAND', 'Alquiler y espacio de stand'), "
                "('IMPRESIONES_EXTERNAS', 'Impresiones externas (artes grandes)'), "
                "('FABRICACION_PINES_LLAVEROS', 'Fabricación de pines y llaveros'), "
                "('MATERIA_PRIMA', 'Materia prima (papel sticker, fotográfico y cartulinas)'), "
                "('SERVICIO_CORTE', 'Servicio de corte de stickers'), "
                "('BOLSAS', 'Bolsas compradas para la feria'), "
                "('TRANSPORTE', 'Transporte (preparación y día de feria)'), "
                "('COMIDA_FERIA', 'Comida consumida durante la feria')"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO core.categorias_producto (id, codigo, nombre, precio_unitario, aplica_promo_5x15) VALUES "
                "(1, 'STICKER_REGULAR', 'Sticker Regular', 5.00, TRUE), "
                "(2, 'STICKER_CHIQUITO', 'Sticker Chiquito', 2.00, TRUE), "
                "(3, 'PAQUETE_6', 'Paquete 6x15', 15.00, FALSE), "
                "(4, 'PAQUETE_10', 'Paquete 10x20', 20.00, FALSE), "
                "(5, 'PIN', 'Pin', 15.00, FALSE), "
                "(6, 'LLAVERO', 'Llavero', 20.00, FALSE), "
                "(7, 'ARTE_GRANDE', 'Arte Grande', 30.00, FALSE)"
            )
        )
        db.session.execute(
            text(
                "INSERT INTO core.disenos (id, titulo, categoria_id, stock_actual, stock_reservado) VALUES "
                "(100, 'Sticker Regalo Gato', 1, 5, 0), "
                "(101, 'Sticker Regalo Dragón', 1, 1, 0)"
            )
        )
        db.session.commit()

    yield flask_app

    with flask_app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db_session(app):
    with app.app_context():
        yield db.session
        db.session.rollback()


@pytest.fixture()
def clean_ops_db(app):
    """Limpia tablas operativas entre pruebas HTTP que ejecutan commit."""
    with app.app_context():
        db.session.execute(
            text(
                "TRUNCATE TABLE ops.venta_items, ops.ventas, ops.gastos_feria, "
                "ops.liquidaciones_feria, ops.cierres_caja, ops.reservas, ops.ferias "
                "RESTART IDENTITY CASCADE"
            )
        )
        db.session.commit()
    yield


@pytest.fixture()
def make_auth_headers(test_rsa_keys):
    priv_pem, _pub_pem = test_rsa_keys

    def _factory(rol: str = "CAJERA", user_id: int = 10, email: str = "camille@negocio.bo") -> dict:
        now = datetime.now(timezone.utc)
        payload = {
            "iss": "http://localhost:8000",
            "aud": "stickers-ferias-api",
            "sub": str(user_id),
            "email": email,
            "rol": rol,
            "ver": 1,
            "type": "access",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=20)).timestamp()),
        }
        token = jwt.encode(payload, priv_pem, algorithm="RS256")
        return {"Authorization": f"Bearer {token}"}

    return _factory