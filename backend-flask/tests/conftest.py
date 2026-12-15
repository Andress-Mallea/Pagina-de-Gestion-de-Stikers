import os
import psycopg2
import pytest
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
def app():
    test_db_uri = _ensure_test_database("test_stickers_flask")
    flask_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": test_db_uri,
        }
    )

    with flask_app.app_context():
        db.session.execute(text("DROP SCHEMA IF EXISTS ops CASCADE"))
        db.session.execute(text("DROP SCHEMA IF EXISTS core CASCADE"))
        db.session.execute(text("CREATE SCHEMA core"))
        db.session.execute(text("CREATE SCHEMA ops"))
        db.session.commit()
        db.create_all()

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