import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-secret-key")
DEBUG = os.getenv("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [
    h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()
]

# Nota: django.contrib.admin se omite intencionalmente (panel propio en React, HU-10..HU-12).
INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "corsheaders",
    "apps.identidad.apps.IdentidadConfig",
    "apps.catalogo.apps.CatalogoConfig",
    "apps.produccion.apps.ProduccionConfig",
    "apps.inventario.apps.InventarioConfig",
    "apps.encargos.apps.EncargosConfig",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "common.exception_handler.DomainExceptionMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# Todas las tablas gestionadas por Django (y django_migrations) viven en el esquema `core`.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "stickers_ferias"),
        "USER": os.getenv("POSTGRES_USER", "stickers_app"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", "cambia_esta_clave_en_local"),
        "HOST": os.getenv("POSTGRES_HOST", "db"),
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
        "OPTIONS": {
            "options": "-c search_path=core,public",
        },
    }
}

LANGUAGE_CODE = "es-bo"
TIME_ZONE = "America/La_Paz"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS = [
    o.strip() for o in os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()
]
CORS_ALLOW_CREDENTIALS = True

# Configuración compartida de JWT RS256 y comunicación interna
JWT_ISSUER = os.getenv("JWT_ISSUER", "http://localhost:8000")
JWT_AUDIENCE = os.getenv("JWT_AUDIENCE", "stickers-ferias-api")
JWT_ACCESS_TTL_MINUTES = int(os.getenv("JWT_ACCESS_TTL_MINUTES", "20"))
JWT_REFRESH_TTL_DAYS = int(os.getenv("JWT_REFRESH_TTL_DAYS", "7"))
JWT_PRIVATE_KEY_PATH = os.getenv("JWT_PRIVATE_KEY_PATH", "/app/secrets/jwt_private.pem")
JWT_PUBLIC_KEY_PATH = os.getenv("JWT_PUBLIC_KEY_PATH", "/app/secrets/jwt_public.pem")
INTERNAL_API_SECRET = os.getenv("INTERNAL_API_SECRET", "dev-internal-secret")