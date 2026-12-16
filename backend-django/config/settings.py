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
# === OAuth (GitHub y Google) y seguridad de sesión ===
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "")
GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET", "")
GITHUB_REDIRECT_URI = os.getenv(
    "GITHUB_REDIRECT_URI",
    "http://localhost:8000/api/auth/oauth/github/callback",
)
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.getenv(
    "GOOGLE_REDIRECT_URI",
    "http://localhost:8000/api/auth/oauth/google/callback",
)

LOGIN_RATE_LIMIT_MAX = int(os.getenv("LOGIN_RATE_LIMIT_MAX", "5"))
LOGIN_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("LOGIN_RATE_LIMIT_WINDOW_SECONDS", "60"))
COOKIE_SECURE = not DEBUG

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Parámetros centralizados para validación de imágenes de diseños
DISENO_IMAGEN_MAX_BYTES = int(os.getenv("DISENO_IMAGEN_MAX_BYTES", str(5 * 1024 * 1024)))
DISENO_IMAGEN_ALLOWED_MIMES = frozenset({"image/jpeg", "image/png", "image/webp"})
DISENO_IMAGEN_ALLOWED_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
# === Seguridad detrás de Nginx TLS y validación estricta en producción ===
USE_X_FORWARDED_HOST = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "Lax")

if not DEBUG:
    _required_prod = {
        "DJANGO_SECRET_KEY": SECRET_KEY,
        "INTERNAL_API_SECRET": INTERNAL_API_SECRET,
        "GITHUB_CLIENT_ID": GITHUB_CLIENT_ID,
        "GITHUB_CLIENT_SECRET": GITHUB_CLIENT_SECRET,
        "GOOGLE_CLIENT_ID": GOOGLE_CLIENT_ID,
        "GOOGLE_CLIENT_SECRET": GOOGLE_CLIENT_SECRET,
    }
    _invalid = [
        k for k, v in _required_prod.items()
        if not v or v.startswith("dev-") or v.startswith("cambia_") or v.startswith("pendiente_")
    ]
    if _invalid:
        raise RuntimeError(
            f"Faltan variables críticas de producción en Django o mantienen valores de ejemplo: {', '.join(_invalid)}"
        )

    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True