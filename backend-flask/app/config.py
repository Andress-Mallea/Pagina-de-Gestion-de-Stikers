import os


class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-flask-secret-key")
    DEBUG = os.getenv("FLASK_DEBUG", "false").strip().lower() in {"1", "true", "yes"}
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "postgresql://stickers_app:cambia_esta_clave_en_local@db:5432/stickers_ferias",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    CORS_ALLOWED_ORIGINS = [
        o.strip()
        for o in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173").split(",")
        if o.strip()
    ]

    # Flask solo recibe la clave pública RS256 para verificar tokens emitidos por Django
    JWT_ISSUER = os.getenv("JWT_ISSUER", "http://localhost:8000")
    JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "stickers-ferias-api")
    JWT_PUBLIC_KEY_PATH = os.getenv("JWT_PUBLIC_KEY_PATH", "/app/secrets/jwt_public.pem")

    # Comunicación síncrona interna hacia Django (stock atómico RN-04, RN-06, RN-10)
    DJANGO_INTERNAL_URL = os.getenv("DJANGO_INTERNAL_URL", "http://backend-django:8000")
    INTERNAL_API_SECRET = os.getenv("INTERNAL_API_SECRET", "dev-internal-secret")